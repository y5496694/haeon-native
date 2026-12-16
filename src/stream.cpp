#include "world.hpp"
namespace hn {
string World::address(V p, int x, int z) const {
    float size = settings().num("tile", 128);
    return std::to_string(int(floorf(p.x / size + .5f)) + x) + "," +
           std::to_string(int(floorf(p.z / size + .5f)) + z);
}
bool World::ready(V p) const {
    if (!data.has("paging")) return true;
    auto key = address(p);
    return !data.at("paging").at("chunks").has(key) || pages.contains(key);
}
void World::install(const string& key, J page) {
    if (!wanted.contains(key) || pages.contains(key)) return;
    int size = int(data.at("paging").at("chunks").at(key)[2].real());
    require(page.object(), "Invalid tile payload");
    Page& p = pages[key];
    p = {std::move(page), size, reads + 1};
    addEntities(p.values, "");
    for (auto& [id, e] : p.values.fields())
        entities.at(id).loaded = true;
    reads++;
    pageEpoch++;
    resident += size;
    peak = std::max(peak, resident);
}
void World::pump(bool wait) {
    if (!data.has("paging")) return;
    auto& idx = data.at("paging");
    auto& chunks = idx.at("chunks");
    std::set<string> centers;
    vector<V> sources;
    auto watch = [&](V p) {
        if (centers.insert(address(p)).second) sources.push_back(p);
    };
    if (observers.empty()) watch(player.feet);
    for (auto p : observers)
        watch(p);
    if (centers == lastCenters && pages.size() == wanted.size()
#ifndef __EMSCRIPTEN__
        && reading.empty()
#endif
    )
        return;
    lastCenters = std::move(centers);
    const int rings = std::clamp(settings().integer("rings", 2), 1, 4);
    wanted.clear();
    std::vector<string> queue;
    auto add = [&](V p, int r) {
        for (int x = -r; x <= r; x++)
            for (int z = -r; z <= r; z++) {
                if (std::max(abs(x), abs(z)) != r) continue;
                string key = address(p, x, z);
                if (chunks.has(key) && wanted.insert(key).second && !pages.contains(key)) queue.push_back(key);
            }
    };
    for (int r = 0; r <= rings; r++) {
        for (auto p : sources)
            add(p, r);
    }
    // Entity definitions point into the owning tile. Detach before freeing its JSON.
    for (auto it = pages.begin(); it != pages.end();) {
        if (wanted.contains(it->first)) {
            ++it;
            continue;
        }
        for (auto& [id, _] : it->second.values.fields()) {
            auto& e = entities.at(id);
            for (int i : e.colliders) {
                physics.bodies[i] = {};
                physics.bodies[i].active = false;
                physics.vacant.push_back(i);
            }
            sensorIds.erase(id);
            entities.erase(id);
        }
        resident -= it->second.bytes;
        it = pages.erase(it);
        ++drops;
        ++pageEpoch;
    }
#ifndef __EMSCRIPTEN__
    // A maximum of four read/parse tasks. No worker mutates the world.
    auto finish = [&](bool drain) {
        for (auto it = reading.begin(); it != reading.end();) {
            if (!drain && it->second.wait_for(std::chrono::seconds(0)) != std::future_status::ready) {
                ++it;
                continue;
            }
            auto key = it->first;
            auto future = std::move(it->second);
            it = reading.erase(it);
            install(key, future.get());
        }
    };
    bool barrier = wait || !ready(player.feet);
    for (auto p : observers)
        barrier = barrier || !ready(p);
    finish(barrier);
    for (auto& key : queue) {
        if (reading.contains(key) || pages.contains(key)) continue;
        if (reading.size() >= 4) {
            if (!barrier) break;
            finish(true);
        }
        auto& range = chunks.at(key);
        auto dir = idx.str("path");
        require(!dir.empty() && dir[0] != '/' && dir.find("..") == string::npos &&
                    dir.find_first_of(":\\") == string::npos,
                "Invalid pack path");
        auto file = folder / path(dir) / (std::to_string(int(range[0].real())) + ".hpk");
        auto start = std::streamoff(range[1].real());
        auto len = size_t(range[2].real());
        reading.emplace(key, std::async(std::launch::async, [file, start, len]() {
                            require(len > 0 && len <= 67108864, "Invalid page length");
                            std::ifstream f(file, std::ios::binary);
                            f.seekg(start);
                            string bytes(len, '\0');
                            require(bool(f.read(bytes.data(), len)), "Cannot read tile from " + utf8(file));
                            return J::parse(bytes);
                        }));
    }
    if (barrier) finish(true);
#endif
}
J World::streamInfo() const {
    auto& idx = data.at("paging");
    J missing = J::list(), keys = J::list();
    for (auto& key : wanted)
        if (!pages.contains(key)) missing.push(key);
    for (auto& [key, _] : pages)
        keys.push(key);
    return {{"total", idx.at("chunks").size()},
            {"loaded", pages.size()},
            {"pages", keys},
            {"requests", missing},
            {"loadedBytes", resident},
            {"peakBytes", peak},
            {"read", reads},
            {"evicted", drops},
            {"bodySlots", physics.bodies.size()},
            {"ready", ready(player.feet)}};
}
} // namespace hn
