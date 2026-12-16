#include "physics.hpp"
#include <numeric>

namespace hn {
namespace {
float lattice(int x, int y, unsigned seed) {
    uint32_t h = uint32_t(x) * 0x8da6b343u ^ uint32_t(y) * 0xd8163841u ^ seed;
    h = (h ^ (h >> 16)) * 0x7feb352du;
    h = (h ^ (h >> 15)) * 0x846ca68bu;
    h ^= h >> 16;
    return (h >> 8) * (2.f / 16777216.f) - 1;
}
float noise(float u, float v, unsigned seed) {
    int i = int(floorf(u)), j = int(floorf(v));
    float x = smooth(u - i), y = smooth(v - j);
    return std::lerp(std::lerp(lattice(i, j, seed), lattice(i + 1, j, seed), x),
                     std::lerp(lattice(i, j + 1, seed), lattice(i + 1, j + 1, seed), x), y);
}
V axis(int i) {
    V v;
    v[i] = 1;
    return v;
}
} // namespace
HeightField::HeightField(const J& d)
    : size(vec(d.at("size"), one)), n(std::clamp(d.integer("resolution", 48), 2, 512)) {
    float freq = d.num("frequency", .06f);
    for (int z = 0; z <= n; z++)
        for (int x = 0; x <= n; x++) {
            float u = float(x) / n - .5f, v = float(z) / n - .5f;
            float f = freq, amplitude = .52f, value = 0;
            for (int k = 0; k < 6; k++) {
                auto origin = vec(d.at("origin"));
                value +=
                    noise((u * size.x + origin.x) * f, (v * size.z + origin.z) * f, d.integer("seed", 1) + k) *
                    amplitude;
                amplitude *= .5f;
                f *= 2.05f;
            }
            if (d.yes("island")) value -= smooth((sqrtf(u * u + v * v) - .27f) / .24f);
            samples.push_back(size.y * value);
        }
}
// Interpolate the very same two triangles per grid square as the renderer.
bool HeightField::sample(V p, float& h, V& normal) const {
    float u = (p.x / size.x + .5f) * n, v = (p.z / size.z + .5f) * n;
    if (u < 0 || v < 0 || u > n || v > n) return false;
    int x = std::min(n - 1, int(u)), z = std::min(n - 1, int(v));
    u -= x;
    v -= z;
    float a = grid(x, z), b = grid(x + 1, z), c = grid(x, z + 1), d = grid(x + 1, z + 1);
    float dx, dz;
    if (u + v <= 1) {
        dx = b - a;
        dz = c - a;
        h = a + u * dx + v * dz;
    } else {
        dx = d - c;
        dz = d - b;
        h = d + (u - 1) * dx + (v - 1) * dz;
    }
    normal = V{-dx * n / size.x, 1, -dz * n / size.z}.unit();
    return true;
}
V Body::invInertia(V v) const {
    if (invMass <= 0) return {};
    if (shape == Shape::sphere) return v * (2.5f * invMass / (half.x * half.x));
    V r = half * half;
    V inv = {1 / (r.y + r.z), 1 / (r.x + r.z), 1 / (r.x + r.y)};
    return q * ((q.inverse() * v) * inv * (3 * invMass));
}
void Body::impulse(V j, V p) {
    if (invMass <= 0) return;
    velocity += j * invMass;
    spin += invInertia(cross(p - center, j));
}
Bounds Body::bounds() const {
    auto m = M::pose({}, q, half);
    V ext = shape == Shape::sphere ? one * half.x : absv(m.x) + absv(m.y) + absv(m.z);
    if (terrain) ext.y = terrain->size.y * 2.1f;
    return {center - ext, center + ext};
}
int Physics::add(Body b) {
    require(b.half.x > 0 && b.half.y > 0 && b.half.z > 0, "Body must have positive dimensions");
    if (b.shape == Shape::terrain) require(b.invMass == 0 && b.terrain, "Heightfield must be fixed");
    if (!vacant.empty()) {
        int idx = vacant.back();
        vacant.pop_back();
        bodies[idx] = std::move(b);
        return idx;
    }
    bodies.push_back(std::move(b));
    return int(bodies.size()) - 1;
}
void Physics::broadPhase() {
    struct Proxy {
        int index;
        Bounds box;
    };
    vector<Proxy> sorted;
    sorted.reserve(bodies.size());
    pairs.clear();
    for (int i = 0; i < int(bodies.size()); i++)
        if (bodies[i].active) sorted.push_back({i, bodies[i].bounds()});
    std::sort(sorted.begin(), sorted.end(), [](auto& a, auto& b) {
        return a.box.lo.x == b.box.lo.x ? a.index < b.index : a.box.lo.x < b.box.lo.x;
    });
    for (size_t i = 0; i < sorted.size(); i++) {
        auto [ia, a] = sorted[i];
        for (size_t j = i + 1; j < sorted.size() && sorted[j].box.lo.x <= a.hi.x; j++) {
            auto [ib, b] = sorted[j];
            if (bodies[ia].invMass + bodies[ib].invMass == 0) continue;
            if (a.hi.y >= b.lo.y && b.hi.y >= a.lo.y && a.hi.z >= b.lo.z && b.hi.z >= a.lo.z)
                pairs.emplace_back(ia, ib);
        }
    }
}
namespace {
// Normal points out of the fixed geometry toward the sphere center.
bool sphereTest(const Body& b, V center, float radius, V& n, float& depth) {
    V p = b.local(center);
    if (b.terrain) {
        float h;
        if (!b.terrain->sample(p, h, n)) return false;
        depth = radius - (p.y - h) * n.y;
        n = b.q * n;
        return depth > 0;
    }
    if (b.shape == Shape::sphere) {
        float l = p.len();
        depth = radius + b.half.x - l;
        n = l > 1e-7f ? (center - b.center) / l : up;
        return depth > 0;
    }
    V d = p - clamp(p, -b.half, b.half);
    float l = d.len();
    if (l >= radius) return false;
    if (l > .000001f) {
        depth = radius - l;
        n = b.q * (d / l);
        return true;
    }
    V gaps = b.half - absv(p);
    int i = gaps.x < gaps.y ? 0 : 1;
    if (gaps.z < gaps[i]) i = 2;
    n = b.q * axis(i) * (p[i] < 0 ? -1.f : 1.f);
    depth = radius + gaps[i];
    return true;
}
V corner(const Body& b, int i) {
    return b.center + b.q * (b.half * V{i & 1 ? 1.f : -1.f, i & 2 ? 1.f : -1.f, i & 4 ? 1.f : -1.f});
}
float projected(const Body& b, V n) {
    return dot(absv(b.q.inverse() * n), b.half);
}
V support(const Body& b, V n) {
    auto dir = b.q.inverse() * n;
    V p;
    for (int i = 0; i < 3; i++)
        p[i] = fabsf(dir[i]) < .0001f ? 0 : copysignf(b.half[i], dir[i]);
    return b.center + b.q * p;
}
// Fifteen candidate separating axes. Collect the penetrating vertices on the
// two support faces, with a single support pair for an edge-only crossing.
void boxPair(const Body& a, const Body& b, int ia, int ib, vector<Contact>& out) {
    V delta = b.center - a.center, normal;
    float best = 1e30f;
    auto test = [&](V ax) {
        if (ax.sq() < 1e-9f) return true;
        ax = ax.unit();
        float d = dot(delta, ax);
        float overlap = projected(a, ax) + projected(b, ax) - fabsf(d);
        if (overlap <= 0) return false;
        if (overlap < best) {
            best = overlap;
            normal = d >= 0 ? ax : -ax;
        }
        return true;
    };
    for (int i = 0; i < 3; i++)
        if (!test(a.q * axis(i)) || !test(b.q * axis(i))) return;
    for (int i = 0; i < 3; i++)
        for (int j = 0; j < 3; j++)
            if (!test(cross(a.q * axis(i), b.q * axis(j)))) return;
    size_t first = out.size();
    auto collect = [&](const Body& x, const Body& y, V n) {
        for (int i = 0; i < 8 && out.size() - first < 4; i++) {
            V v = corner(x, i), r = absv(y.local(v)) - y.half;
            if (std::max({r.x, r.y, r.z}) > .0002f) continue;
            float d = dot(v - y.center, n) + projected(y, n);
            if (d < 0 || d > best + .001f) continue;
            V p = v - n * (d * .5f);
            bool close = false;
            for (size_t j = first; j < out.size(); j++)
                close |= (p - out[j].point).sq() < 1e-6f;
            if (!close) out.push_back({ia, ib, normal, p, d});
        }
    };
    collect(a, b, normal);
    collect(b, a, -normal);
    if (out.size() == first)
        out.push_back({ia, ib, normal, (support(a, normal) + support(b, -normal)) * .5f, best});
}
void collide(const Body& a, const Body& b, int ia, int ib, vector<Contact>& out) {
    if (b.shape == Shape::sphere) {
        V n;
        float depth;
        if (sphereTest(a, b.center, b.half.x, n, depth))
            out.push_back({ia, ib, n, b.center - n * (b.half.x - depth * .5f), depth});
        return;
    }
    if (a.shape == Shape::sphere) {
        collide(b, a, ib, ia, out);
        return;
    }
    if (b.terrain) {
        collide(b, a, ib, ia, out);
        return;
    }
    if (a.terrain) {
        for (int k = 0; k < 8; k++) {
            V p = corner(b, k), n;
            float dep;
            if (sphereTest(a, p, 0, n, dep)) out.push_back({ia, ib, n, p, dep});
        }
        return;
    }
    boxPair(a, b, ia, ib, out);
}
float eff(const Body& b, V p, V n) {
    V r = p - b.center;
    return b.invMass + dot(cross(b.invInertia(cross(r, n)), r), n);
}
void solve(Body& a, Body& b, Contact& c) {
    V p = c.point, n = c.n;
    auto apply = [&](V j) {
        a.impulse(-j, p);
        b.impulse(j, p);
    };
    V dv = b.velocityAt(p) - a.velocityAt(p);
    float j = (c.target - dot(dv, n)) / (eff(a, p, n) + eff(b, p, n));
    float previous = c.normalImpulse;
    c.normalImpulse = std::max(0.f, previous + j);
    apply(n * (c.normalImpulse - previous));
    dv = b.velocityAt(p) - a.velocityAt(p);
    V t = dv - n * dot(dv, n);
    if (t.sq() < 1e-12f) return;
    t = t.unit();
    V jt = c.tangentImpulse - t * (dot(dv, t) / (eff(a, p, t) + eff(b, p, t)));
    float limit = sqrtf(a.friction * b.friction) * c.normalImpulse;
    if (jt.sq() > limit * limit) jt = jt.unit() * limit;
    apply(jt - c.tangentImpulse);
    c.tangentImpulse = jt;
}
// For linear motion, distance squared to the closest point on an OBB is
// quadratic between face-plane crossings. This keeps corners round and
// avoids the false hits produced by intersecting an expanded AABB.
bool sphereTOI(const Body& target, V start, V velocity, float r, float limit, float& time, V& normal) {
    if (target.shape == Shape::terrain) return false;
    V p = target.local(start), v = target.q.inverse() * velocity, h = target.half;
    float depth;
    if (sphereTest(target, start, r, normal, depth)) {
        time = 0;
        return true;
    }
    if (target.shape == Shape::sphere) {
        r += h.x;
        h = V{};
    }
    double cuts[8] = {0, limit};
    int count = 2;
    for (int k = 0; k < 3; k++) {
        double end = p[k] + double(v[k]) * limit;
        if (std::min(double(p[k]), end) > double(h[k]) + r || std::max(double(p[k]), end) < -double(h[k]) - r)
            return false;
        if (v[k] == 0 || h[k] == 0) continue;
        for (int sign : {-1, 1}) {
            double t = (sign * double(h[k]) - p[k]) / v[k];
            if (t > 0 && t < limit) cuts[count++] = t;
        }
    }
    std::sort(cuts, cuts + count);
    for (int j = 1; j < count; j++) {
        double lo = cuts[j - 1], hi = cuts[j], mid = (lo + hi) * .5;
        if (lo == hi) continue;
        double a = 0, b = 0, c = -double(r) * r;
        for (int k = 0; k < 3; k++) {
            double x = p[k] + v[k] * mid;
            if (std::abs(x) <= h[k]) continue;
            double w = v[k], d = p[k] + w * lo - std::copysign(double(h[k]), x);
            a += w * w;
            b += d * w;
            c += d * d;
        }
        double disc = b * b - a * c;
        if (a <= 0 || disc < 0 || b > 0) continue;
        double t = lo + (-b - std::sqrt(disc)) / a;
        if (t < lo - 1e-10 || t > hi + 1e-10) continue;
        t = std::clamp(t, lo, hi);
        V n;
        for (int k = 0; k < 3; k++) {
            double x = p[k] + v[k] * t;
            n[k] = float(x - std::clamp(x, -double(h[k]), double(h[k])));
        }
        normal = target.q * n.unit();
        time = float(t);
        return normal.sq() > .9f;
    }
    return false;
}
void advance(vector<Body>& bodies, float dt) {
    for (auto& b : bodies)
        if (b.active && b.invMass > 0) b.center += b.velocity * dt;
}
// Solve in impact order, re-sweeping with the new velocities. Orientations
// stay fixed until the end of this substep. Fail closed on an impact storm.
bool drift(vector<Body>& bodies, float dt, vector<Contact>& impacts) {
    for (int iteration = 0; dt > 0; iteration++) {
        float earliest = dt;
        Contact hit{};
        hit.a = -1;
        for (int j = 0; j < int(bodies.size()); j++) {
            auto& b = bodies[j];
            if (!b.active || !b.ccd || b.invMass <= 0 || b.shape != Shape::sphere) continue;
            for (int i = 0; i < int(bodies.size()); i++) {
                auto& a = bodies[i];
                if (i == j || !a.active || (a.ccd && i < j)) continue;
                V u = b.velocity - (a.invMass > 0 ? a.velocity : V{}), n;
                float t;
                if (u.sq() < 1e-10f || !sphereTOI(a, b.center, u, b.half.x, earliest, t, n) ||
                    dot(n, u) >= -1.e-5f)
                    continue;
                earliest = t;
                hit = {i, j, n, {}, 0};
            }
        }
        if (hit.a < 0) {
            advance(bodies, dt);
            break;
        }
        if (iteration == 32) return false;
        advance(bodies, earliest);
        dt -= earliest;
        auto& a = bodies[hit.a];
        auto& b = bodies[hit.b];
        hit.point = b.center - hit.n * b.half.x;
        float speed = dot(b.velocityAt(hit.point) - a.velocityAt(hit.point), hit.n);
        if (speed < -.7f) hit.target = -speed * std::max(a.bounce, b.bounce);
        solve(a, b, hit);
        V bias = hit.n * (.00001f / (a.invMass + b.invMass));
        b.center += bias * b.invMass;
        a.center -= bias * a.invMass;
        impacts.push_back(hit);
    }
    return true;
}
} // namespace
std::optional<Hit> Physics::sweep(V origin, V direction, float range, float radius) const {
    require(radius > 0 && range > 0, "Sphere sweep needs positive radius and distance");
    V d = direction.unit();
    require(d.sq() > .99f, "Sphere sweep needs a direction");
    std::optional<Hit> nearest;
    for (auto& b : bodies) {
        V n;
        float t;
        if (!b.active || !sphereTOI(b, origin, d, radius, range, t, n)) continue;
        range = t;
        nearest = Hit{b.id, origin + d * t - n * radius, n, t};
        if (t == 0) break;
    }
    return nearest;
}
void Physics::step(float seconds) {
    ccdLimited = 0;
    vector<Contact> impacts;
    float dt = seconds / substeps;
    for (int sub = 0; sub < substeps; sub++) {
        for (auto& b : bodies)
            if (b.active && b.invMass > 0) {
                b.velocity.y -= gravity * dt;
                b.velocity *= 1 / (1 + b.drag * dt);
                b.spin *= 1 / (1 + b.drag * dt);
            }
        if (!drift(bodies, dt, impacts)) ccdLimited++;
        for (auto& b : bodies)
            if (b.active && b.invMass > 0) {
                float s = b.spin.len();
                if (s > 1e-7f) b.q = (Q::axis(b.spin / s, s * dt) * b.q).unit();
            }
        broadPhase();
        contacts.clear();
        for (auto [i, j] : pairs)
            collide(bodies[i], bodies[j], i, j, contacts);
        for (auto& c : contacts) {
            auto& a = bodies[c.a];
            auto& b = bodies[c.b];
            float v = dot(b.velocityAt(c.point) - a.velocityAt(c.point), c.n);
            c.target = v < -.7f ? -v * std::max(a.bounce, b.bounce) : 0;
        }
        for (int it = 0; it < iterations; it++)
            for (auto& c : contacts)
                solve(bodies[c.a], bodies[c.b], c);
        // Split positional correction from kinetic impulses to avoid adding bounce.
        for (size_t i = 0; i < contacts.size();) {
            auto& c = contacts[i];
            float d = c.depth;
            size_t j = i + 1;
            while (j < contacts.size() && contacts[j].a == c.a && contacts[j].b == c.b) {
                d = std::max(d, contacts[j].depth);
                j++;
            }
            auto& a = bodies[c.a];
            auto& b = bodies[c.b];
            V shift = c.n * (.78f * std::max(0.f, d - .0005f) / (a.invMass + b.invMass));
            a.center -= shift * a.invMass;
            b.center += shift * b.invMass;
            i = j;
        }
    }
    ccdHits = int(impacts.size());
    contacts.insert(contacts.end(), impacts.begin(), impacts.end());
}
void Physics::move(Character& c, V desired, bool jump, float jumpSpeed, float seconds) {
    c.velocity.x = desired.x;
    c.velocity.z = desired.z;
    if (jump && c.grounded) {
        c.velocity.y = jumpSpeed;
        c.grounded = false;
    }
    c.velocity.y = std::max(-80.f, c.velocity.y - gravity * seconds);
    int steps = std::clamp(int(ceilf(c.velocity.len() * seconds / (.4f * c.radius))), 1, 64);
    bool onFloor = c.grounded;
    for (int sub = 0; sub < steps; sub++) {
        V before = c.feet;
        c.feet += c.velocity * (seconds / steps);
        c.grounded = false;
        auto resolve = [&](bool floorOnly) {
            for (auto& b : bodies)
                if (b.active) {
                    // A rotation-independent sphere bounds the entire box. Keep terrain
                    // columns open below the surface so a low spawn can still recover.
                    auto delta = c.feet - b.center;
                    if (!b.terrain) {
                        float extent = (b.shape == Shape::sphere ? b.half.x : b.half.len()) + c.radius;
                        if (fabsf(delta.x) > extent || fabsf(delta.z) > extent || delta.y > extent ||
                            delta.y + c.height < -extent)
                            continue;
                    } else if (fabsf(b.q.v.x) + fabsf(b.q.v.z) == 0 &&
                               delta.x * delta.x + delta.z * delta.z > b.half.sq() + .01f)
                        continue;
                    for (int k = 0; k < 4; k++) {
                        V center = c.feet + up * (c.radius + (c.height - 2 * c.radius) * k / 3.f), n;
                        float dep;
                        if (!sphereTest(b, center, c.radius, n, dep)) continue;
                        if (n.y > .64f && c.velocity.y <= 0) {
                            c.feet.y += dep / n.y;
                            c.velocity.y = 0;
                            c.grounded = true;
                        } else if (!floorOnly) {
                            c.feet += n * dep;
                            float speed = std::min(0.f, dot(c.velocity, n));
                            if (b.invMass > 0) b.impulse(n * (speed * .45f / b.invMass), center - n * c.radius);
                            c.velocity -= n * speed;
                        }
                    }
                }
        };
        for (int i = 0; i < 3; i++)
            resolve(false);
        if (!c.grounded && onFloor && c.velocity.y <= 0) {
            float y = c.feet.y;
            c.feet.y = before.y - .095f;
            resolve(true);
            if (!c.grounded) c.feet.y = y;
        }
        onFloor = c.grounded;
    }
}
std::optional<Hit> Physics::cast(V o, V d, float range) const {
    std::optional<Hit> nearest;
    d = d.unit();
    if (d.sq() < .99f) return nearest;
    for (auto& b : bodies)
        if (b.active) {
            V p = b.local(o), v = b.q.inverse() * d, n;
            float t = 0;
            if (b.shape == Shape::sphere) {
                float k = dot(p, v), disc = k * k - p.sq() + b.half.x * b.half.x;
                if (disc < 0) continue;
                t = -k - sqrtf(disc);
                if (t < 0) t = -k + sqrtf(disc);
                n = (p + v * t).unit();
            } else if (b.terrain) {
                float stride = std::max(.01f, std::min(b.half.x, b.half.z) / b.terrain->n * .5f);
                float h = 0;
                bool hit = false;
                for (int i = 0; t <= range && i < 65536; i++, t += stride) {
                    V at = p + v * t;
                    if (!b.terrain->sample(at, h, n) || at.y > h) continue;
                    float l = std::max(0.f, t - stride), r = t;
                    for (int j = 0; j < 15; j++) {
                        float m = (l + r) * .5f;
                        V x = p + v * m;
                        if (b.terrain->sample(x, h, n) && x.y <= h)
                            r = m;
                        else
                            l = m;
                    }
                    t = r;
                    hit = true;
                    break;
                }
                if (!hit) continue;
            } else {
                float end = range;
                for (int k = 0; k < 3; k++) {
                    if (fabsf(v[k]) < 1e-8f) {
                        if (fabsf(p[k]) > b.half[k]) end = -1;
                        continue;
                    }
                    float low = (-b.half[k] - p[k]) / v[k], high = (b.half[k] - p[k]) / v[k];
                    if (low > high) std::swap(low, high);
                    if (low > t) {
                        t = low;
                        n = axis(k) * (v[k] > 0 ? -1.f : 1.f);
                    }
                    end = std::min(end, high);
                }
                if (t > end) continue;
            }
            if (t < 0 || t > range) continue;
            range = t;
            nearest = Hit{b.id, o + d * t, b.q * n, t};
        }
    return nearest;
}
J Physics::stats() const {
    size_t active = 0, dynamic = 0;
    for (auto& b : bodies)
        if (b.active) {
            active++;
            dynamic += b.invMass > 0;
        }
    return {{"bodies", active},      {"dynamic", dynamic},
            {"pairs", pairs.size()}, {"contacts", contacts.size()},
            {"ccdHits", ccdHits},    {"ccdLimited", ccdLimited},
            {"substeps", substeps},  {"iterations", iterations}};
}
} // namespace hn
