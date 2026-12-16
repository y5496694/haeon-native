#include "geometry.hpp"
#include <queue>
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
void Scene::virtualDraw(const World& w, float aspect, bool full, int height) {
    auto view = w.camera();
    float sy = tanf(view.fov * rad * .5f), sx = sy * aspect;
    int budget = w.settings().integer("geometryPages", 64);
    float tolerance = w.settings().num("pixelError", 3);
    size_t input = 0, submitted = 0, bytes = 0, loads = 0;
    struct Work {
        const DrawPart* part;
        M tx;
        int node;
        float error;
        bool operator<(const Work& b) const { return error < b.error; }
    };
    std::priority_queue<Work> heap;
    auto propose = [&](const DrawPart& part, M tx, int idx) {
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
        heap.push({&part, tx, idx, projected});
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
                propose(part, tx, 0);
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
                propose(*item.part, item.tx, child);
        } else
            selected.push_back(item);
    }
    std::set<PageKey> pinned;
    for (auto& item : selected)
        pinned.emplace(item.part->hvg, item.node);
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
            std::ifstream stream(tree.file, std::ios::binary);
            stream.seekg(page.offset);
            Mesh m;
            m.vertices.resize(page.vertices);
            m.indices.resize(page.indices);
            stream.read(reinterpret_cast<char*>(m.vertices.data()), m.vertices.size() * sizeof(Vertex));
            stream.read(reinterpret_cast<char*>(m.indices.data()), m.indices.size() * 4);
            require(bool(stream), "Geometry short read");
            for (auto i : m.indices)
                require(i < m.vertices.size(), "Bad mesh index");
            resident[key] = {addMesh(std::move(m)), 0};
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
    virtualStats = J{{"budget", budget},         {"resident", resident.size()}, {"selected", selected.size()},
                     {"sourceTriangles", input}, {"triangles", submitted},      {"bytes", bytes},
                     {"reads", pageReads},       {"evicted", pageEvictions},    {"newPages", loads}};
}
} // namespace hn
