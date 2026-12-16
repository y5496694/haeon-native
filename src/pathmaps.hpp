#pragma once
#include "platform.hpp"
#include "geometry.hpp"
#include <array>
#include <cstring>

namespace hn {
// Rows 1..N map materials to base, tangent normal and ORM chains.
// A chain consists of consecutive {offset,width,height,levelCount} rows.
// Texels are little endian RGBA8. Row zero contains global scene flags.
struct PathMaps {
    using Row = std::array<uint32_t, 4>;
    using Key = std::pair<string, bool>;
    vector<Row> table;
    vector<uint32_t> pixels;
    uint32_t count = 0, levels = 0, reduced = 0;
    bool alpha = false;

    static size_t texels(int w, int h) {
        size_t size = 0;
        for (;;) {
            size += size_t(w) * h;
            if (w == 1 && h == 1) return size;
            w = std::max(w / 2, 1);
            h = std::max(h / 2, 1);
        }
    }
    static Pixels down(const Pixels& src, bool srgb) {
        // Cover the last row and column even for odd and one-dimensional images.
        int w = std::max(1, src.w / 2), h = std::max(1, src.h / 2);
        Pixels dst{w, h, vector<unsigned char>(size_t(w) * h * 4)};
        static const auto linear = []() {
            std::array<float, 256> values{};
            for (int i = 0; i < 256; i++)
                values[i] = powf(i / 255.f, 2.2f);
            return values;
        }();
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++) {
                float sum[4] = {};
                int n = 0;
                for (int j = y * src.h / h; j < (y + 1) * src.h / h; j++)
                    for (int i = x * src.w / w; i < (x + 1) * src.w / w; i++) {
                        auto p = &src.data[(size_t(j) * src.w + i) * 4];
                        for (int c = 0; c < 4; c++)
                            sum[c] += srgb && c < 3 ? linear[p[c]] : p[c] / 255.f;
                        ++n;
                    }
                for (int c = 0; c < 4; c++) {
                    float val = sum[c] / n;
                    if (srgb && c < 3) val = powf(val, 1 / 2.2f);
                    dst.data[(size_t(y) * w + x) * 4 + c] =
                        static_cast<unsigned char>(std::clamp(val * 255 + .5f, 0.f, 255.f));
                }
            }
        return dst;
    }
    PathMaps(const World& world, const Scene& scene, uint32_t mb) {
        require(mb > 0 && mb <= 1024, "Path texture budget must be 1..1024 MiB");
        size_t remaining = size_t(mb) * 262144;
        std::map<Key, uint32_t> chains;
        const auto env = world.settings().str("environment");
        if (!env.empty()) chains[{env, true}] = 0;
        for (auto& mat : scene.materials) {
            alpha |= mat.opacity < 1.f;
            if (!mat.albedo.empty()) chains[{mat.albedo, true}] = 0;
            if (!mat.normal.empty()) chains[{mat.normal, false}] = 0;
            if (!mat.orm.empty()) chains[{mat.orm, false}] = 0;
        }
        table.resize(1 + scene.materials.size());
        require(chains.size() <= remaining, "Insufficient map budget");
        for (auto& [key, base] : chains) {
            auto& [name, color] = key;
            auto it = scene.embedded.find(name);
            auto image =
                it != scene.embedded.end() ? decodeImage(it->second) : decodeImage(bytesOf(world.asset(name)));
            size_t allowance = remaining / (chains.size() - count);
            if (texels(image.w, image.h) > allowance) {
                reduced++;
                do {
                    image = down(image, color);
                } while (texels(image.w, image.h) > allowance);
            }
            if (color) {
                for (size_t pixel = 3; pixel < image.data.size(); pixel += 4)
                    if (image.data[pixel] < 255) {
                        alpha = true;
                        break;
                    }
            }
            remaining -= texels(image.w, image.h);
            base = uint32_t(table.size());
            for (;;) {
                size_t start = pixels.size();
                table.push_back({uint32_t(start), uint32_t(image.w), uint32_t(image.h), 0});
                pixels.resize(start + size_t(image.w) * image.h);
                std::memcpy(pixels.data() + start, image.data.data(), image.data.size());
                levels++;
                if (image.w == 1 && image.h == 1) break;
                image = down(image, color);
            }
            table[base][3] = uint32_t(table.size()) - base;
            count++;
        }
        if (pixels.empty()) pixels.push_back(0xffffffffU);
        auto id = [&](const string& name, bool color) { return name.empty() ? 0U : chains.at({name, color}); };
        table[0] = {id(env, true), uint32_t(alpha), count, 0};
        uint32_t index = 1;
        for (auto& mat : scene.materials)
            table[index++] = {id(mat.albedo, true), id(mat.normal, false), id(mat.orm, false), 0};
    }
};
} // namespace hn
