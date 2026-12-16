#pragma once
#include "geometry.hpp"
namespace hn {
// The shader follows escape links in this preorder array. Each leaf owns up to four triangles.
struct RayNode {
    F4 lower, upper;
};
struct RayTri {
    F4 a, e, f, base;
    V middle() const { return a.xyz() + (e.xyz() + f.xyz()) / 3; }
};
struct SurfaceNormals {
    F4 a, b, c, uvAB, uvCMaterial;
};
struct Rays {
    vector<SurfaceNormals> normals;
    vector<RayNode> nodes;
    vector<RayTri> tris;
    size_t rebuilds = 0, omitted = 0;
    vector<unsigned char> last;
    struct Bounds {
        V lo = one * 1e30f, hi = -one * 1e30f;
        void add(V point) {
            for (int j = 0; j < 3; j++) {
                lo[j] = std::min(lo[j], point[j]);
                hi[j] = std::max(hi[j], point[j]);
            }
        }
        void include(const RayTri& tri) {
            add(tri.a.xyz());
            add(tri.a.xyz() + tri.e.xyz());
            add(tri.a.xyz() + tri.f.xyz());
        }
        void merge(const Bounds& other) {
            add(other.lo);
            add(other.hi);
        }
        float area() const {
            V s = hi - lo;
            return s.x * s.y + s.y * s.z + s.x * s.z;
        }
    };
    vector<unsigned> order;
    vector<unsigned char> previousLayout;
    size_t refits = 0;
    unsigned sinceBuild = 0;
    // Binned surface-area heuristic isolates broad floors and walls from dense props.
    unsigned build(unsigned b, unsigned end, unsigned depth = 0) {
        Bounds box, centers;
        for (unsigned i = b; i < end; i++) {
            box.include(tris[i]);
            centers.add(tris[i].middle());
        }
        unsigned slot = unsigned(nodes.size());
        nodes.emplace_back();
        int count = int(end - b);
        if (count > 4) {
            constexpr int bins = 12;
            struct Bin {
                Bounds box;
                int count = 0;
            };
            float best = 1e35f;
            int axis = -1, cut = 0;
            auto bucket = [&](const RayTri& t, int k) {
                float u = (t.middle()[k] - centers.lo[k]) / (centers.hi[k] - centers.lo[k]);
                return std::clamp(int(u * bins), 0, bins - 1);
            };
            for (int k = 0; k < 3 && depth < 32; k++) {
                if (centers.hi[k] - centers.lo[k] < 1e-6f) continue;
                Bin parts[bins];
                for (unsigned j = b; j < end; j++) {
                    auto& r = parts[bucket(tris[j], k)];
                    r.box.include(tris[j]);
                    r.count++;
                }
                float suffix[bins]{};
                Bounds rightBox, leftBox;
                int nr = 0, nl = 0;
                for (int i = bins - 1; i >= 0; i--) {
                    if (parts[i].count) rightBox.merge(parts[i].box);
                    nr += parts[i].count;
                    suffix[i] = nr ? nr * rightBox.area() : 0;
                }
                for (int i = 0; i + 1 < bins; i++) {
                    if (parts[i].count) leftBox.merge(parts[i].box);
                    nl += parts[i].count;
                    if (!nl || nl == count) continue;
                    float cost = leftBox.area() * nl + suffix[i + 1];
                    if (cost < best) {
                        best = cost;
                        axis = k;
                        cut = i;
                    }
                }
            }
            unsigned mid = b + count / 2;
            if (axis >= 0)
                mid = unsigned(std::partition(tris.begin() + b, tris.begin() + end,
                                              [&](const RayTri& t) { return bucket(t, axis) <= cut; }) -
                               tris.begin());
            build(b, mid, depth + 1);
            build(mid, end, depth + 1);
            count = 0;
        }
        nodes[slot] = {{box.lo - one * .0001f, float(nodes.size())},
                       {box.hi + one * .0001f, count ? float(b * 8 + count) : 0.f}};
        return slot;
    }
    // Keep leaf ordering when animation moves vertices without changing topology.
    void refit() {
        for (size_t j = nodes.size(); j-- > 0;) {
            auto& node = nodes[j];
            unsigned packed = unsigned(node.upper.w);
            Bounds box;
            if (!packed) {
                const auto& l = nodes[j + 1];
                const auto& r = nodes[size_t(l.lower.w)];
                box.add(l.lower.xyz());
                box.add(l.upper.xyz());
                box.add(r.lower.xyz());
                box.add(r.upper.xyz());
            } else {
                for (unsigned i = 0; i < (packed & 7); i++)
                    box.include(tris[(packed >> 3) + i]);
                box.lo -= one * .0001f;
                box.hi += one * .0001f;
            }
            node.lower = {box.lo, node.lower.w};
            node.upper = {box.hi, node.upper.w};
        }
        refits++;
        sinceBuild++;
    }
    bool update(const World& world, const Scene& s) {
        vector<unsigned char> signature, layout;
        auto push = [&](const auto& value) {
            auto data = reinterpret_cast<const unsigned char*>(&value);
            signature.insert(signature.end(), data, data + sizeof(value));
        };
        const int budget = world.settings().integer("rayBudget", 100000);
        const float span = world.settings().num("rayRange", 40);
        auto eye = world.camera().eye;
        const bool smooth = world.settings().str("rayBackend", "d3d11") != "d3d11";
        push(smooth);
        push(budget);
        push(span);
        struct Object {
            const Draw* draw;
            M tx;
            float distance;
        };
        vector<Object> list;
        size_t total = 0;
        for (auto& d : s.draws) {
            const Mesh& m = s.meshes[d.mesh];
            for (const M& tx : d.transforms) {
                float r = m.radius * sqrtf(std::max({tx.x.sq(), tx.y.sq(), tx.z.sq()}));
                float dist = (tx * m.center - eye).len() - r;
                if (dist > span) continue;
                list.push_back({&d, tx, dist});
                total += m.indices.size() / 3;
                auto raw = reinterpret_cast<const unsigned char*>(&m.version);
                layout.insert(layout.end(), raw, raw + sizeof(m.version));
                push(m.version);
                push(d.material);
                push(d.shadow);
                auto& material = s.materials[d.material];
                push(material.base);
                push(material.emission);
                push(material.metal);
                push(material.roughness);
                push(material.scale);
                push(material.opacity);
                push(tx);
            }
        }
        if (total > size_t(budget)) push(eye);
        for (auto& [index, vertices] : s.deformed) {
            push(index);
            push(vertices.size());
            if (!vertices.empty()) {
                auto data = reinterpret_cast<const unsigned char*>(vertices.data());
                signature.insert(signature.end(), data, data + vertices.size() * sizeof(Vertex));
            }
        }
        if (signature == last) return false;
        last = std::move(signature);
        bool reuse = total <= size_t(budget) && total > 0 && layout == previousLayout &&
                     order.size() == total && sinceBuild < 90;
        previousLayout = std::move(layout);
        if (!reuse) {
            nodes.clear();
            tris.clear();
            order.clear();
        }
        normals.clear();
        size_t next = 0;
        omitted = 0;
        if (total > size_t(budget))
            std::stable_sort(list.begin(), list.end(),
                             [](const Object& a, const Object& b) { return a.distance < b.distance; });
        for (auto& obj : list) {
            auto& d = *obj.draw;
            const auto& tx = obj.tx;
            auto& indices = s.meshes[d.mesh].indices;
            if (next + indices.size() / 3 > size_t(budget)) {
                omitted += indices.size() / 3;
                continue;
            }
            auto& v = s.deformed.contains(d.mesh) ? s.deformed.at(d.mesh) : s.meshes[d.mesh].vertices;
            auto& mat = s.materials[d.material];
            for (size_t j = 0; j + 2 < indices.size(); j += 3) {
                V p = tx * v[indices[j]].p, u = tx * v[indices[j + 1]].p - p, f = tx * v[indices[j + 2]].p - p;
                RayTri tri{
                    {p, d.shadow ? 1.f : 0.f}, {u, float(next)}, {f, mat.metal}, {mat.base, mat.emission}};
                if (smooth) {
                    const auto& a = v[indices[j]];
                    const auto& b = v[indices[j + 1]];
                    const auto& c = v[indices[j + 2]];
                    float k = mat.scale;
                    normals.push_back({{tx.normal(a.n), mat.roughness},
                                       {tx.normal(b.n), float(mat.style)},
                                       {tx.normal(c.n), mat.opacity},
                                       {a.u * k, a.v * k, b.u * k, b.v * k},
                                       {c.u * k, c.v * k, float(d.material + 1), mat.accent}});
                }
                if (reuse)
                    tris[order[next]] = tri;
                else
                    tris.push_back(tri);
                next++;
            }
        }
        if (reuse)
            refit();
        else if (!tris.empty()) {
            build(0, unsigned(tris.size()));
            rebuilds++;
            sinceBuild = 0;
            order.resize(tris.size());
            for (unsigned i = 0; i < tris.size(); i++)
                order[size_t(tris[i].e.w)] = i;
        }
        return true;
    }
};
} // namespace hn
