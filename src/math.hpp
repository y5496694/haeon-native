#pragma once
#include "json.hpp"
#include <algorithm>
#include <array>
#include <numbers>
#include <limits>

namespace hn {
constexpr float pi = std::numbers::pi_v<float>, rad = pi / 180, deg = 180 / pi, tau = pi * 2;
inline float sat(float f) {
    return std::clamp(f, 0.f, 1.f);
}
inline float smooth(float x) {
    x = sat(x);
    return x * x * (3 - 2 * x);
}
struct V {
    float x = 0, y = 0, z = 0;
    float& operator[](int i) { return i == 0 ? x : i == 1 ? y : z; }
    float operator[](int i) const { return i == 0 ? x : i == 1 ? y : z; }
    V operator-() const { return {-x, -y, -z}; }
    V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
    V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
    V operator*(float s) const { return {x * s, y * s, z * s}; }
    V operator*(V b) const { return {x * b.x, y * b.y, z * b.z}; }
    V operator/(float s) const { return *this * (1 / s); }
    V& operator+=(V b) { return *this = *this + b; }
    V& operator-=(V b) { return *this = *this - b; }
    V& operator*=(float s) { return *this = *this * s; }
    float sq() const { return x * x + y * y + z * z; }
    float len() const { return sqrtf(sq()); }
    V unit() const {
        float l = len();
        return l > 1e-9f ? *this / l : V{};
    }
    J json() const { return A{x, y, z}; }
};
constexpr V up{0, 1, 0}, right{1, 0, 0}, front{0, 0, -1}, one{1, 1, 1};
inline V vec(const J& j, V d = {}) {
    return j.size() < 3 ? d : V{j[0].f(), j[1].f(), j[2].f()};
}
inline float dot(V a, V b) {
    return a.x * b.x + a.y * b.y + a.z * b.z;
}
inline V cross(V a, V b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline V absv(V a) {
    return {fabsf(a.x), fabsf(a.y), fabsf(a.z)};
}
inline V mix(V a, V b, float t) {
    return a + (b - a) * t;
}
inline V clamp(V a, V lo, V hi) {
    for (int i = 0; i < 3; i++)
        a[i] = std::clamp(a[i], lo[i], hi[i]);
    return a;
}
inline V color(string s) {
    if (s.size() < 7) return one;
    V c;
    for (int i = 0; i < 3; i++) {
        auto v = std::stoi(s.substr(1 + 2 * i, 2), nullptr, 16) / 255.f;
        c[i] = powf(v, 2.2f);
    }
    return c;
}
struct F4 {
    float x = 0, y = 0, z = 0, w = 0;
    F4() = default;
    F4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {}
    F4(V v, float f = 0) : x(v.x), y(v.y), z(v.z), w(f) {}
    V xyz() const { return {x, y, z}; }
};
struct Q {
    V v;
    float w = 1;
    Q operator*(Q q) const { return {q.v * w + v * q.w + cross(v, q.v), w * q.w - dot(v, q.v)}; }
    Q inverse() const { return {-v, w}; }
    Q unit() const {
        float s = 1 / sqrtf(std::max(1.e-18f, dot(v, v) + w * w));
        return {v * s, w * s};
    }
    V operator*(V p) const {
        V t = cross(v, p) * 2;
        return p + t * w + cross(v, t);
    }
    static Q axis(V a, float angle) { return {a * sinf(angle * .5f), cosf(angle * .5f)}; }
    static Q euler(V angles) {
        return axis(up, angles.y * rad) * axis(right, angles.x * rad) * axis(-front, angles.z * rad);
    }
    V angles() const {
        V z = *this * (-front), x = *this * right, y = *this * up;
        return V{asinf(std::clamp(-z.y, -1.f, 1.f)), atan2f(z.x, z.z), atan2f(x.y, y.y)} * deg;
    }
    J json() const { return A{v.x, v.y, v.z, w}; }
};
inline Q slerp(Q a, Q b, float t) {
    float d = dot(a.v, b.v) + a.w * b.w;
    if (d < 0) {
        b.v = -b.v;
        b.w = -b.w;
        d = -d;
    }
    float u = 1 - t;
    if (d < .9995f) {
        float th = acosf(d);
        u = sinf(th * u) / sinf(th);
        t = sinf(th * t) / sinf(th);
    }
    return Q{a.v * u + b.v * t, a.w * u + b.w * t}.unit();
}
// Column basis. Parent * local composes transforms, including non-uniform scaling.
struct M {
    V x = right, y = up, z = -front, p{};
    V dir(V v) const { return x * v.x + y * v.y + z * v.z; }
    V operator*(V v) const { return dir(v) + p; }
    M operator*(const M& b) const { return {dir(b.x), dir(b.y), dir(b.z), *this * b.p}; }
    V normal(V v) const { return (cross(y, z) * v.x + cross(z, x) * v.y + cross(x, y) * v.z).unit(); }
    static M pose(V p, Q q = {}, V s = one) { return {q * right * s.x, q * up * s.y, q * (-front) * s.z, p}; }
};
struct Rng {
    uint32_t state;
    uint32_t next() {
        state = state * 1664525u + 1013904223u;
        return state;
    }
    float unit() { return (next() >> 8) * (1.f / 16777216.f); }
    float range(float a, float b) { return a + (b - a) * unit(); }
    V cube() { return {unit() - .5f, unit() - .5f, unit() - .5f}; }
};
inline uint32_t hashId(const string& s) {
    uint32_t h = 2166136261u;
    for (unsigned char c : s)
        h = (h ^ c) * 16777619u;
    return h;
}
} // namespace hn
