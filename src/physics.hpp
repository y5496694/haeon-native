#pragma once
#include "math.hpp"
#include <memory>
#include <optional>

namespace hn {
struct HeightField {
    V size;
    int n;
    vector<float> samples;
    explicit HeightField(const J& desc);
    float grid(int i, int j) const { return samples[j * (n + 1) + i]; }
    bool sample(V p, float& height, V& normal) const;
};
enum class Shape { box, sphere, terrain };
struct Bounds {
    V lo, hi;
};
struct Body {
    string id;
    Shape shape = Shape::box;
    bool active = true;
    V center, half = one * .5f, velocity, spin, offset;
    Q q;
    float invMass = 0, friction = .58f, bounce = .08f, drag = .025f;
    std::shared_ptr<HeightField> terrain;
    bool ccd = false;
    V local(V p) const { return q.inverse() * (p - center); }
    V invInertia(V v) const;
    V velocityAt(V p) const { return velocity + cross(spin, p - center); }
    void impulse(V j, V at);
    Bounds bounds() const;
};
struct Contact {
    int a, b;
    V n, point;
    float depth;
    float target = 0, normalImpulse = 0;
    V tangentImpulse{};
};
struct Character {
    V feet, velocity;
    bool grounded = false;
    float radius = .34f, height = 1.78f;
};
struct Hit {
    string id;
    V point, normal;
    float distance;
};
struct Physics {
    vector<Body> bodies;
    vector<int> vacant;
    vector<Contact> contacts;
    vector<std::pair<int, int>> pairs;
    float gravity = 18;
    int substeps = 2, iterations = 10;
    int add(Body b);
    void broadPhase();
    void step(float seconds);
    void move(Character& c, V desired, bool jump, float jumpSpeed, float seconds);
    std::optional<Hit> cast(V origin, V direction, float distance) const;
    int ccdHits = 0, ccdLimited = 0;
    std::optional<Hit> sweep(V origin, V direction, float range, float radius) const;
    J stats() const;
};
} // namespace hn
