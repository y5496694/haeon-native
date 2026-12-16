#include "geometry.hpp"
#include <queue>
#include <chrono>
namespace hn {
void Scene::openGeometry(const string& id, const fs::path& path) {
    if (hierarchies.contains(id)) return;
    std::ifstream in(path, std::ios::binary);
    char magic[4]{};
    uint32_t size = 0;
    in.read(magic, 4);
    in.read(reinterpret_cast<char*>(&size), 4);
    require(in && string(magic, 4) == "HVG1" && size <= 32 * 1024 * 1024, "Invalid geometry header");
    string raw(size, '\0');
    in.read(raw.data(), size);
    require(bool(in), "Missing geometry header");
    auto meta = J::parse(raw);
    auto length = fs::file_size(path);
#ifdef __EMSCRIPTEN__
    if (building->data.at("virtualFiles").has(id))
        length = uint64_t(building->data.at("virtualFiles").at(id).at("size").real());
#endif
    Tree tree{path, {}, meta.integer("triangles")};
    auto& array = meta.at("nodes");
    require(array.array() && array.size() > 0, "Empty tree");
    std::set<int> used;
    for (const auto& desc : array.items()) {
        Page page{vec(desc.at("center")),   desc.num("radius"),     desc.num("error"), 0,
                  desc.integer("vertices"), desc.integer("indices")};
        require(page.vertices > 0 && page.vertices <= 196608 && page.indices > 0 && page.indices % 3 == 0 &&
                    page.indices <= 196608,
                "Invalid geometry count");
        require(desc.at("at").real(-1) >= 0 && desc.at("at").real() <= double(length), "Invalid page offset");
        page.offset = 8 + size + uint64_t(desc.at("at").real());
        require(page.offset + page.vertices * sizeof(Vertex) + page.indices * 4 <= length,
                "Truncated geometry page");
        if (desc.at("children").size()) {
            require(desc.at("children").size() == 2, "Bad node");
            for (int k = 0; k < 2; k++) {
                int child = int(desc.at("children")[k].real());
                require(child > int(tree.nodes.size()) && child < int(array.size()) &&
                            used.insert(child).second,
                        "Invalid page link");
                page.children[k] = child;
            }
        }
        tree.nodes.push_back(page);
    }
    hierarchies.emplace(id, std::move(tree));
}
namespace {
size_t byteLength(const Scene::Page& p) {
    return size_t(p.vertices) * sizeof(Vertex) + size_t(p.indices) * 4;
}
Mesh readCluster(const fs::path& file, const Scene::Page& page, bool single = false) {
    std::ifstream stream(file, std::ios::binary);
    if (!single)
        stream.seekg(page.offset);
    else
        require(fs::file_size(file) == byteLength(page), "Invalid geometry range");
    Mesh m;
    m.vertices.resize(page.vertices);
    m.indices.resize(page.indices);
    stream.read(reinterpret_cast<char*>(m.vertices.data()), m.vertices.size() * sizeof(Vertex));
    stream.read(reinterpret_cast<char*>(m.indices.data()), m.indices.size() * 4);
    require(bool(stream), "Geometry short read");
    for (auto index : m.indices)
        require(index < m.vertices.size(), "Bad mesh index");
    return m;
}
} // namespace
void Scene::acceptGeometry(const PageKey& key, const fs::path& file) {
    if (!wantedGeometry.contains(key) || staging.contains(key) || resident.contains(key)) return;
    auto& page = hierarchies.at(key.first).nodes.at(key.second);
    staging.emplace(key, readCluster(file, page, true));
    pageBytes += byteLength(page);
}
void Scene::virtualDraw(const World& w, float aspect, bool full, int height) {
    auto view = w.camera();
    float sy = tanf(view.fov * rad * .5f), sx = sy * aspect;
    int budget = w.settings().integer("geometryPages", 64);
    float tolerance = w.settings().num("pixelError", 3);
    size_t input = 0, submitted = 0, bytes = 0, loads = 0;
    struct Work {
        const DrawPart* part;
        std::pair<string, size_t> instance;
        M tx;
        int node;
        float error;
        bool operator<(const Work& b) const { return error < b.error; }
    };
    std::priority_queue<Work> heap;
    using PartId = std::pair<string, size_t>;
    vector<Work> previous;
    auto propose = [&](const DrawPart& part, const PartId& instance, M tx, int idx) {
        auto& pg = hierarchies.at(part.hvg).nodes[idx];
        V rel = tx * pg.center - view.eye;
        float scale = sqrtf(std::max({tx.x.sq(), tx.y.sq(), tx.z.sq()}));
        float radius = pg.radius * scale, z = dot(rel, view.forward);
        if (z - radius > view.farPlane ||
            (!full &&
             (z + radius < 0 || fabsf(dot(view.horizontal, rel)) > z * sx + radius * sqrtf(1 + sx * sx) ||
              fabsf(dot(view.vertical, rel)) > z * sy + radius * sqrtf(1 + sy * sy))))
            return;
        float projected = pg.error * scale * height / (2 * sy * std::max(.03f, z - radius));
        heap.push({&part, instance, tx, idx, projected});
    };
    for (auto& [id, list] : parts)
        for (auto& part : list)
            if (!part.hvg.empty()) {
                auto& e = w.entities.at(id);
                if (!e.loaded || !e.visible) continue;
                auto tx = e.transform() * part.local;
                float d = (view.eye - tx.p).len();
                if (d < part.nearRange || (part.farRange > 0 && d > part.farRange)) continue;
                input += hierarchies.at(part.hvg).original;
                PartId instance{id, size_t(&part - list.data())};
                if (auto it = lastCut.find(instance); it != lastCut.end())
                    for (int old : it->second)
                        if (resident.contains({part.hvg, old}))
                            previous.push_back({&part, instance, tx, old, 0});
                propose(part, instance, tx, 0);
            }
    require(int(heap.size()) <= budget, "Increase world.geometryPages to cover visible mesh roots");
    vector<Work> selected;
    while (!heap.empty()) {
        auto item = heap.top();
        heap.pop();
        auto& node = hierarchies.at(item.part->hvg).nodes[item.node];
        if (item.error > tolerance && node.children[0] >= 0 &&
            int(heap.size() + selected.size() + 2) <= budget) {
            for (int child : node.children)
                propose(*item.part, item.instance, item.tx, child);
        } else
            selected.push_back(item);
    }
    std::set<PageKey> pinned;
    size_t targetCount = selected.size(), pending = 0;
    J requests = J::list();
    for (auto& item : selected)
        pinned.emplace(item.part->hvg, item.node);
    wantedGeometry = pinned;
    std::erase_if(staging, [&](auto& entry) { return !pinned.contains(entry.first); });
    int workers = std::clamp(w.settings().integer("geometryIO", 0), 0, 8);
#ifndef __EMSCRIPTEN__
    // A captured page descriptor owns no pointers to live scene objects.
    for (auto it = geometryJobs.begin(); it != geometryJobs.end();) {
        if (!blockGeometry && it->second.wait_for(std::chrono::seconds(0)) != std::future_status::ready) {
            ++it;
            continue;
        }
        auto mesh = it->second.get();
        if (pinned.contains(it->first)) staging.emplace(it->first, std::move(mesh));
        it = geometryJobs.erase(it);
    }
#else
    workers = workers ? workers : 6;
#endif
    for (auto& key : pinned) {
        if (resident.contains(key) || staging.contains(key)) continue;
        auto& tree = hierarchies.at(key.first);
        const auto& page = tree.nodes.at(key.second);
#ifdef __EMSCRIPTEN__
        if (w.data.at("virtualFiles").has(key.first)) {
            ++pending;
            if (requests.size() < size_t(workers))
                requests.push(J{{"asset", key.first},
                                {"node", key.second},
                                {"offset", size_t(page.offset)},
                                {"bytes", byteLength(page)}});
            continue;
        }
#else
        if (workers && !blockGeometry) {
            ++pending;
            if (geometryJobs.size() < size_t(workers) && !geometryJobs.contains(key)) {
                geometryJobs.emplace(key, std::async(std::launch::async, [file = tree.file, page]() {
                                         return readCluster(file, page);
                                     }));
                pageBytes += byteLength(page);
            }
            continue;
        }
#endif
        staging.emplace(key, readCluster(tree.file, page));
        pageBytes += byteLength(page);
    }
    if (pending) {
        // Commit a full cut atomically. Do not evict a currently displayed ancestor on a partial read.
        selected = std::move(previous);
        pinned.clear();
        for (auto& item : selected)
            pinned.emplace(item.part->hvg, item.node);
    } else {
        lastCut.clear();
        for (auto& item : selected)
            lastCut[item.instance].push_back(item.node);
    }
    while (int(resident.size()) > budget ||
           int(resident.size()) + int(std::count_if(pinned.begin(), pinned.end(),
                                                    [&](auto& k) { return !resident.contains(k); })) >
               budget) {
        auto victim = resident.end();
        for (auto it = resident.begin(); it != resident.end(); it++)
            if (!pinned.contains(it->first) &&
                (victim == resident.end() || it->second.used < victim->second.used))
                victim = it;
        require(victim != resident.end(), "Missing eviction candidate");
        int mesh = victim->second.mesh;
        meshes[mesh] = Mesh{};
        unused.push_back(mesh);
        resident.erase(victim);
        pageEvictions++;
    }
    for (auto& item : selected) {
        auto& part = *item.part;
        auto& tree = hierarchies.at(part.hvg);
        auto& page = tree.nodes[item.node];
        PageKey key{part.hvg, item.node};
        if (!resident.contains(key)) {
            require(staging.contains(key), "Geometry not staged");
            resident[key] = {addMesh(std::move(staging.at(key))), 0};
            staging.erase(key);
            loads++;
            pageReads++;
        }
        auto& cached = resident.at(key);
        cached.used = ++pageClock;
        draws.push_back({cached.mesh, part.material, part.shadow, {item.tx}});
        instanceCount++;
        submitted += page.indices / 3;
    }
    for (auto& [key, r] : resident)
        bytes += meshes[r.mesh].vertices.size() * sizeof(Vertex) + meshes[r.mesh].indices.size() * 4;
    size_t stagedBytes = 0;
    for (auto& [key, m] : staging)
        stagedBytes += m.vertices.size() * sizeof(Vertex) + m.indices.size() * 4;
    virtualStats = J{{"ready", pending == 0},
                     {"desired", targetCount},
                     {"pending", pending},
                     {"io", workers},
                     {"readBytes", pageBytes},
                     {"requests", requests},
                     {"stagedBytes", stagedBytes},
                     {"budget", budget},
                     {"resident", resident.size()},
                     {"selected", selected.size()},
                     {"sourceTriangles", input},
                     {"triangles", submitted},
                     {"bytes", bytes},
                     {"reads", pageReads},
                     {"evicted", pageEvictions},
                     {"newPages", loads}};
}
} // namespace hn
