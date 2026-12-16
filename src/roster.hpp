#pragma once
#include "world.hpp"
#include <bit>
#include <array>
#include <algorithm>

namespace hn {
// Private host-to-gateway binary channel. The first block has exactly the HNP2
// player layout. Spawn points and sensor occupancy never enter a public packet.
struct Roster {
    static constexpr size_t record = 51;
    string blocks, spawns, neighbors;
    vector<V> positions;
    std::map<string, uint16_t> prompts;
    J names = J::list(), inside = J::obj();

    template <typename T> static void put(string& dest, T value) {
        static_assert(std::endian::native == std::endian::little);
        static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
        dest.append(reinterpret_cast<const char*>(&value), sizeof(value));
    }
    static void vec3(string& dest, V v) {
        put(dest, v.x);
        put(dest, v.y);
        put(dest, v.z);
    }
    template <typename P> void add(const string& id, const P& p, bool persist) {
        require(id.size() == 24, "Expected a player key");
        auto hex = [](char c) {
            if (c >= '0' && c <= '9') return int(c - '0');
            require(c >= 'a' && c <= 'f', "Invalid player key");
            return int(c - 'a' + 10);
        };
        for (size_t i = 0; i < 24; i += 2)
            blocks.push_back(char(hex(id[i]) * 16 + hex(id[i + 1])));
        put(blocks, uint32_t(p.ack));
        vec3(blocks, p.body.feet);
        put(blocks, p.pitch);
        put(blocks, p.yaw);
        vec3(blocks, p.body.velocity);
        put(blocks, uint8_t(p.body.grounded));
        auto [it, fresh] = prompts.emplace(p.prompt, uint16_t(prompts.size()));
        if (fresh) names.push(p.prompt);
        put(blocks, it->second);
        positions.push_back(p.body.feet);
        if (persist) {
            vec3(spawns, p.spawn);
            if (p.inside.size()) inside[id] = p.inside;
        }
    }
    // Horizontal cells produce candidates. Check exact squared 3D distance,
    // retaining stable ordering so neighboring views can share a packet.
    void filter(double radius) {
        if (radius == 0 || positions.empty()) return;
        require(radius >= .001 && radius <= 1000000, "Invalid visibility radius");
        using Cell = std::pair<int64_t, int64_t>;
        auto cell = [&](V p) -> Cell {
            return {int64_t(std::floor(p.x / radius)), int64_t(std::floor(p.z / radius))};
        };
        std::map<Cell, vector<uint16_t>> buckets;
        for (size_t j = 0; j < positions.size(); ++j)
            buckets[cell(positions[j])].push_back(uint16_t(j));
        vector<uint16_t> list;
        for (V p : positions) {
            list.clear();
            auto [x, z] = cell(p);
            for (int i = -1; i <= 1; ++i)
                for (int j = -1; j <= 1; ++j) {
                    auto it = buckets.find({x + i, z + j});
                    if (it == buckets.end()) continue;
                    for (auto idx : it->second) {
                        auto other = positions[idx];
                        double dx = double(p.x) - other.x, dy = double(p.y) - other.y,
                               dz = double(p.z) - other.z;
                        if (dx * dx + dy * dy + dz * dz <= radius * radius) list.push_back(idx);
                    }
                }
            if (list.size() == positions.size()) {
                put(neighbors, uint16_t(0)); // entire roster
            } else {
                std::sort(list.begin(), list.end());
                put(neighbors, uint16_t(list.size()));
                for (auto i : list)
                    put(neighbors, i);
            }
        }
    }
    string finish(J& envelope, double radius) {
        filter(radius);
        require(blocks.size() == positions.size() * record, "Incompatible player record");
        envelope["labels"] = std::move(names);
        envelope["regions"] = std::move(inside);
        envelope["bytes"] = blocks.size() + spawns.size() + neighbors.size();
        return std::move(blocks) + spawns + neighbors;
    }
};
} // namespace hn
