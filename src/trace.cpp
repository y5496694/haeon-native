// Offline reference renderer. Traversal uses an immutable, median-split triangle BVH.
// Primary and indirect rays share geometry, including objects behind the camera.
#include "renderer.hpp"
#include <atomic>
#include <thread>
#include <chrono>
namespace hn {
namespace {
struct Triangle {
    V a, e, f;
    int mat;
    V normals[3];
    float u[3], v[3];
    V center() const { return a + (e + f) / 3; }
};
struct Box {
    V lo = one * 1e30f, hi = -one * 1e30f;
    int left = -1, right = -1, start = 0, count = 0;
    void include(V p) {
        for (int i = 0; i < 3; i++) {
            lo[i] = std::min(lo[i], p[i]);
            hi[i] = std::max(hi[i], p[i]);
        }
    }
    bool hit(V origin, V inv, float limit) const {
        V t0 = (lo - origin) * inv, t1 = (hi - origin) * inv;
        float nearT = 0;
        for (int i = 0; i < 3; i++) {
            nearT = std::max(nearT, std::min(t0[i], t1[i]));
            limit = std::min(limit, std::max(t0[i], t1[i]));
        }
        return limit >= nearT;
    }
};
struct Intersection {
    float distance;
    int id = -1;
    float u = 0, v = 0;
};
V tangent(V n) {
    return cross(fabsf(n.y) > .95f ? right : up, n).unit();
}
V lobe(V n, float phi, float cosTheta) {
    V x = tangent(n), y = cross(n, x);
    return n * cosTheta + (x * cosf(phi) + y * sinf(phi)) * sqrtf(sat(1 - cosTheta * cosTheta));
}
V fresnel(V f0, float c) {
    return f0 + (one - f0) * powf(1 - sat(c), 5);
}
V sample(const Pixels& p, float u, float v, bool linearize) {
    int x = std::clamp(int((u - floorf(u)) * p.w), 0, p.w - 1);
    int y = std::clamp(int((v - floorf(v)) * p.h), 0, p.h - 1);
    auto c = &p.data[4 * (y * p.w + x)];
    V b = V{float(c[0]), float(c[1]), float(c[2])} / 255;
    if (linearize)
        for (int i = 0; i < 3; ++i)
            b[i] = powf(b[i], 2.2f);
    return b;
}
struct Integrator {
    vector<Triangle> triangles;
    vector<Box> nodes;
    const Scene& scene;
    std::map<string, Pixels> textures;
    V sun, radiance, zenith, horizon;
    float ibl, fill;
    string env;
    Integrator(const World& w, const Scene& s) : scene(s) {
        auto& cfg = w.settings();
        sun = vec(cfg.at("sun"), {.42f, .3f, -1}).unit();
        radiance = color(cfg.str("sunlight", "#ffdfae")) * cfg.num("energy", 2) * 2.4f;
        zenith = color(cfg.str("zenith", "#5782bd"));
        horizon = color(cfg.str("horizon", "#ffe7cc"));
        env = cfg.str("environment");
        ibl = cfg.num("ibl", 1);
        fill = cfg.num("fill", .79f);
        auto load = [&](const string& name) {
            if (!name.empty() && !textures.contains(name))
                textures[name] =
                    decodeImage(s.embedded.contains(name) ? s.embedded.at(name) : bytesOf(w.asset(name)));
        };
        load(env);
        for (auto& m : s.materials) {
            load(m.albedo);
            load(m.normal);
            load(m.orm);
        }
        size_t total = 0;
        for (auto& d : s.draws)
            total += s.meshes[d.mesh].indices.size() / 3 * d.transforms.size();
        require(total > 0 && total <= 4000000,
                "Trace requires 1..4000000 triangles. Reduce the visible radius or instance count.");
        triangles.reserve(total);
        for (auto& d : s.draws) {
            auto& mesh = s.meshes[d.mesh];
            auto& verts = s.deformed.contains(d.mesh) ? s.deformed.at(d.mesh) : mesh.vertices;
            for (auto& tx : d.transforms)
                for (size_t i = 0; i + 2 < mesh.indices.size(); i += 3) {
                    Triangle t{};
                    t.mat = d.material;
                    V p[3];
                    for (int k = 0; k < 3; k++) {
                        auto& v = verts[mesh.indices[i + k]];
                        p[k] = tx * v.p;
                        t.normals[k] = tx.normal(v.n);
                        t.u[k] = v.u;
                        t.v[k] = v.v;
                    }
                    t.a = p[0];
                    t.e = p[1] - p[0];
                    t.f = p[2] - p[0];
                    if (cross(t.e, t.f).sq() > 1.e-18f) triangles.push_back(t);
                }
        }
        require(!triangles.empty(), "No nondegenerate triangles");
        build(0, int(triangles.size()));
    }
    int build(int start, int end) {
        Box b, centers;
        for (int i = start; i < end; i++) {
            auto& t = triangles[i];
            b.include(t.a);
            b.include(t.a + t.e);
            b.include(t.a + t.f);
            centers.include(t.center());
        }
        int id = int(nodes.size());
        nodes.emplace_back();
        if (end - start <= 6) {
            b.start = start;
            b.count = end - start;
        } else {
            auto d = centers.hi - centers.lo;
            int axis = d.x > d.y ? 0 : 1;
            if (d.z > d[axis]) axis = 2;
            int mid = (start + end) / 2;
            std::nth_element(
                triangles.begin() + start, triangles.begin() + mid, triangles.begin() + end,
                [axis](const auto& a, const auto& b) { return a.center()[axis] < b.center()[axis]; });
            b.left = build(start, mid);
            b.right = build(mid, end);
        }
        nodes[id] = b;
        return id;
    }
    Intersection intersect(V o, V d, float maxT = 1e20f, bool shadow = false) const {
        V inv;
        for (int k = 0; k < 3; k++)
            inv[k] = fabsf(d[k]) < 1e-18f ? 1e24f : 1 / d[k];
        Intersection hit{maxT};
        int stack[64] = {0}, top = 1;
        while (top) {
            const Box& node = nodes[stack[--top]];
            if (!node.hit(o, inv, hit.distance)) continue;
            if (!node.count) {
                stack[top++] = node.left;
                stack[top++] = node.right;
                continue;
            }
            for (int i = node.start; i < node.start + node.count; i++) {
                auto& t = triangles[i];
                V p = cross(d, t.f);
                float det = dot(t.e, p);
                if (fabsf(det) < 1.e-10f) continue;
                float reciprocal = 1 / det;
                V a = o - t.a;
                float u = dot(a, p) * reciprocal;
                if (u < 0 || u > 1) continue;
                V q = cross(a, t.e);
                float v = dot(d, q) * reciprocal;
                if (v < 0 || v + u > 1) continue;
                float dist = dot(t.f, q) * reciprocal;
                if (dist < .0002f || dist >= hit.distance) continue;
                hit = {dist, i, u, v};
                if (shadow) return hit;
            }
        }
        return hit;
    }
    V sky(V d) const {
        if (!env.empty())
            return sample(textures.at(env), .5f + atan2f(d.z, d.x) / tau,
                          acosf(std::clamp(d.y, -1.f, 1.f)) / pi, true) *
                   ibl;
        return mix(horizon, zenith, sqrtf(sat(d.y))) * fill * std::clamp(1 + d.y, .15f, 1.f);
    }
    V path(V o, V d, int depth, Rng& rng) const {
        V throughput = one, out{};
        for (int bounce = 0; bounce < depth; bounce++) {
            auto h = intersect(o, d);
            if (h.id < 0) {
                out += throughput * sky(d);
                break;
            }
            const auto& t = triangles[h.id];
            const auto& m = scene.materials[t.mat];
            V p = o + d * h.distance, v = -d;
            auto interp = [&](auto& a) { return a[0] * (1 - h.u - h.v) + a[1] * h.u + a[2] * h.v; };
            V n = interp(t.normals).unit();
            if (dot(n, v) < 0) n = -n;
            V ng = cross(t.e, t.f).unit();
            if (dot(ng, v) < 0) ng = -ng;
            if (n.sq() < .9f) n = ng;
            float U = interp(t.u) * m.scale, W = interp(t.v) * m.scale;
            V base = m.base;
            float metal = m.metal, r = m.roughness;
            if (!m.albedo.empty()) base = base * sample(textures.at(m.albedo), U, W, true);
            if (!m.orm.empty()) {
                auto packed = sample(textures.at(m.orm), U, W, false);
                base *= packed.x;
                r *= packed.y;
                metal *= packed.z;
            }
            if (!m.normal.empty()) {
                V map = sample(textures.at(m.normal), U, W, false) * 2 - one;
                V tx = (t.e * (t.v[2] - t.v[0]) - t.f * (t.v[1] - t.v[0])).unit();
                V ty = (t.f * (t.u[1] - t.u[0]) - t.e * (t.u[2] - t.u[0])).unit();
                float sign =
                    (t.u[1] - t.u[0]) * (t.v[2] - t.v[0]) < (t.u[2] - t.u[0]) * (t.v[1] - t.v[0]) ? -1.f : 1.f;
                n = (n * map.z + (tx * map.x + ty * map.y) * sign).unit();
            }
            r = std::clamp(r, .04f, 1.f);
            V f0 = mix(one * .04f, base, metal);
            out += throughput * base * (m.emission + (m.style == 4 ? 1.f : 0.f));
            if (m.style == 4) break;
            o = p + ng * std::max(.001f, absv(p).len() * 2.e-7f);
            auto direct = [&](V l, V light, float distance) {
                float nl = sat(dot(n, l)), nv = std::max(.001f, dot(n, v));
                if (nl <= 0 || dot(ng, l) <= 0 || intersect(o, l, distance, true).id >= 0) return;
                V half = (l + v).unit();
                float nh = sat(dot(n, half)), a = r * r, k = (r + 1) * (r + 1) / 8;
                V fr = fresnel(f0, dot(v, half));
                float f = nh * nh * (a * a - 1) + 1, D = a * a / (pi * f * f + 1.e-8f);
                float G = .25f / ((nl + (1 - nl) * k) * (nv + (1 - nv) * k));
                out += throughput * ((one - fr) * base * ((1 - metal) / pi) + fr * (D * G)) * light * nl;
            };
            direct(lobe(sun, tau * rng.unit(), 1 - rng.unit() * .00011f), radiance, 1.e20f);
            for (auto& light : scene.lights) {
                V delta = light.pos - p;
                float l = delta.len();
                if (l >= light.range || l < .0001f || dot(light.dir, -delta / l) < light.cosAngle) continue;
                float fall = 1 - l / light.range;
                direct(delta / l, light.tint * (6 * fall * fall), l - .002f);
            }
            // Mix GGX reflection and cosine-weighted diffuse transport.
            float odds = .18f + .76f * metal;
            if (rng.unit() < odds) {
                float u = rng.unit(), a = r * r;
                V half = lobe(n, rng.unit() * tau, sqrtf((1 - u) / (1 + (a * a - 1) * u)));
                float vh = dot(v, half);
                if (vh <= 0) break;
                d = half * (2 * vh) - v;
                float k = a * .5f, nv = sat(dot(n, v)), nl = sat(dot(n, d));
                if (nl <= 0) break;
                float visibility = nl / ((nl * (1 - k) + k) * (nv * (1 - k) + k));
                throughput =
                    throughput * fresnel(f0, vh) * (visibility * vh / (std::max(.001f, dot(n, half)) * odds));
            } else {
                d = lobe(n, rng.unit() * tau, sqrtf(rng.unit()));
                throughput = throughput * base * (one - fresnel(f0, dot(n, v))) * ((1 - metal) / (1 - odds));
            }
            if (dot(ng, d) <= 0 || throughput.sq() < .00001f) break;
            if (bounce >= 2) {
                float pContinue = std::clamp(std::max({throughput.x, throughput.y, throughput.z}), .08f, .95f);
                if (rng.unit() > pContinue) break;
                throughput *= 1 / pContinue;
            }
        }
        return clamp(out, {}, one * 32);
    }
};
} // namespace

J trace(World& w, Scene& s, int width, int height, const J& op) {
    auto begin = std::chrono::steady_clock::now();
    auto file = path(op.str("path"));
    require(file.extension() == ".png", "Trace uses PNG");
    auto camera = w.camera();
    int spp = std::clamp(op.integer("samples", 16), 1, 4096),
        depth = std::clamp(op.integer("bounces", 4), 1, 16);
    float aspect = float(width) / height, sy = tanf(camera.fov * rad * .5f);
    float focus = op.num("focus", 5), aperture = op.num("aperture"), exposure = w.settings().num("exposure", 1);
    bool panorama = op.yes("panorama"), denoise = op.yes("denoise", true);
    require(!panorama || width == height * 2, "Panorama requires a 2:1 output");
    s.collect(w, aspect, true, height);
    const Integrator renderer(w, s);
    vector<unsigned char> pixels(size_t(width) * height * 4, 255);
    vector<V> image(size_t(width) * height);
    vector<int> material(image.size(), -1);
    vector<float> z(image.size(), 1.e8f);
    auto direction = [&](float x, float y) {
        if (panorama) {
            float angle = (x / width - .5f) * tau, polar = pi * (y / height);
            return V{cosf(angle) * sinf(polar), cosf(polar), sinf(angle) * sinf(polar)};
        }
        return camera.forward + camera.horizontal * ((2 * x / width - 1) * sy * aspect) +
               camera.vertical * ((1 - 2 * y / height) * sy);
    };
    std::atomic<int> row{0};
    unsigned lanes = std::clamp(std::thread::hardware_concurrency(), 1u, 16u);
    vector<std::jthread> pool;
    for (unsigned i = 0; i < lanes; i++)
        pool.emplace_back([&]() {
            for (int y = row++; y < height; y = row++) {
                for (int x = 0; x < width; x++) {
                    int j = y * width + x;
                    Rng rng{(unsigned(j) + 12345u) * 2654435761u ^ unsigned(op.integer("seed", 42))};
                    V sum;
                    if (denoise) {
                        auto h = renderer.intersect(camera.eye, direction(x + .5f, y + .5f).unit());
                        if (h.id >= 0) {
                            z[j] = h.distance;
                            material[j] = renderer.triangles[h.id].mat;
                        }
                    }
                    for (int k = 0; k < spp; k++) {
                        float u = rng.unit(), v = rng.unit();
                        V dir = direction(x + u, y + v);
                        float r = sqrtf(rng.unit()) * aperture, phi = rng.unit() * tau;
                        V lens = camera.horizontal * (r * cosf(phi)) + camera.vertical * (r * sinf(phi));
                        sum += renderer.path(camera.eye + lens, (dir * focus - lens).unit(), depth, rng);
                    }
                    image[j] = sum * (exposure / spp);
                }
            }
        });
    pool.clear();
    // Joint, edge-aware à trous passes preserve discontinuities in depth and material.
    if (denoise) {
        // Clamp isolated high-energy samples before edge-aware smoothing.
        vector<V> next = image;
        for (int y = 1; y < height - 1; y++)
            for (int x = 1; x < width - 1; x++) {
                int j = y * width + x;
                V sum{};
                int count = 0;
                float high = 0;
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++) {
                        int k = j + dy * width + dx;
                        if (k == j || material[j] != material[k]) continue;
                        high = std::max(high, image[k].len());
                        sum += image[k];
                        count++;
                    }
                if (count >= 5 && image[j].len() > high * 1.23f + .053f) next[j] = sum / float(count);
            }
        image.swap(next);
        for (int step : {1, 2, 4}) {
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++) {
                    int j = y * width + x;
                    V acc{};
                    float total = 0;
                    float bound =
                        (.12f + image[j].len() * .65f) * std::clamp(6.f / sqrtf(float(spp)), .55f, 1.8f) / step;
                    for (int dy = -2; dy <= 2; dy++)
                        for (int dx = -2; dx <= 2; dx++) {
                            int a = x + dx * step, b = y + dy * step;
                            if (a < 0 || a >= width || b < 0 || b >= height) continue;
                            int k = b * width + a;
                            if (material[j] != material[k]) continue;
                            float delta = (z[k] - z[j]) / (.003f + z[j] * .009f * step);
                            float error = (image[k] - image[j]).sq() / (bound * bound);
                            float weight =
                                1.f / ((1 + dx * dx + dy * dy) * (1 + delta * delta + error * error));
                            acc += image[k] * weight;
                            total += weight;
                        }
                    next[j] = acc / total;
                }
            image.swap(next);
        }
    }
    for (size_t j = 0; j < image.size(); j++)
        for (int c = 0; c < 3; c++) {
            float a = image[j][c];
            float mapped = sat(a * (2.51f * a + .03f) / (a * (2.43f * a + .59f) + .14f));
            pixels[4 * j + 2 - c] = static_cast<unsigned char>(255 * powf(mapped, 1 / 2.2f) + .5f);
        }
    savePng(file, width, height, pixels.data(), width * 4);
    return J{{"png", utf8(file)},
             {"spp", spp},
             {"panorama", panorama},
             {"denoise", denoise},
             {"bounces", depth},
             {"triangles", renderer.triangles.size()},
             {"nodes", renderer.nodes.size()},
             {"seconds", std::chrono::duration<double>(std::chrono::steady_clock::now() - begin).count()}};
}
} // namespace hn
