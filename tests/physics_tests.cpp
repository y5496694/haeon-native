#include "physics.hpp"
#include <iostream>
using namespace hn;
static Body box(V p, V half, float inv = 0) {
    Body b;
    b.center = p;
    b.half = half;
    b.invMass = inv;
    return b;
}
static Body ball(V p, float r) {
    Body b = box(p, one * r, 1);
    b.shape = Shape::sphere;
    return b;
}
static void near(float x, float y, float eps, string name) {
    require(fabsf(x - y) < eps, name + ": " + std::to_string(x) + " vs " + std::to_string(y));
}
int main() try {
    auto data = J::parse(R"({"id":"\ud83d\ude80","label":"\ud574\uc628","v":[1,-2,3.2e-3]})");
    require(data.str("label") == "해온" && data == J::parse(data.dump()), "UTF-8 JSON roundtrip");
    Physics scene;
    scene.add(box({0, -.5f, 0}, {18, .5f, 18}));
    scene.add(ball({-3, 4, 0}, .5f));
    scene.add(box({1, 3, 0}, one * .5f, 1));
    scene.add(box({1, 5, 0}, one * .5f, 1));
    scene.bodies[1].velocity = {1, 0, 0};
    for (int i = 0; i < 420; i++)
        scene.step(1.f / 60);
    near(scene.bodies[1].center.y, .5f, .01f, "resting sphere");
    near(scene.bodies[2].center.y, .5f, .03f, "bottom crate");
    near(scene.bodies[3].center.y, 1.5f, .055f, "top crate");
    Physics free;
    free.gravity = 0;
    Body left = ball({-2, 0, 0}, .5f), other = ball({2, 0, 0}, .5f);
    left.velocity = {3, 0, 0};
    other.velocity = {-2, 0, 0};
    left.bounce = other.bounce = 1;
    left.drag = other.drag = 0;
    free.add(left);
    free.add(other);
    for (int i = 0; i < 60; i++)
        free.step(1.f / 60);
    near(free.bodies[0].velocity.x, -2, .001f, "elastic impact");
    near(free.bodies[1].velocity.x, 3, .001f, "elastic impact");
    auto angled = box({0, 1, -4}, {3, 1, .2f});
    angled.q = Q::euler({0, 45, 0});
    scene.add(angled);
    auto hit = scene.cast({0, 1, -1}, front, 6);
    require(hit.has_value() && hit->normal.x > .6f, "rotated ray hit");
    near(hit->distance, 3 - .2f * sqrtf(2.f), .001f, "rotated wall");
    Body spin = box({}, one, 1);
    spin.impulse(up * 2, right);
    near(spin.spin.z, 3, .001f, "angular impulse");
    Body ground = box({}, V{5, 1, 5});
    ground.shape = Shape::terrain;
    ground.terrain = std::make_shared<HeightField>(J{{"size", A{10, 2, 10}}, {"seed", 123}});
    Physics terrain;
    terrain.add(ground);
    auto ray = terrain.cast({1, 6, 1}, -up, 10);
    require(ray.has_value(), "heightfield ray");
    float h;
    V normal;
    ground.terrain->sample({1, 0, 1}, h, normal);
    near(ray->point.y, h, .001f, "heightfield surface");
    Physics crowd;
    for (int i = 0; i < 1000; i++)
        crowd.add(box({i * 3.f, 0, 0}, one, 1));
    crowd.broadPhase();
    require(crowd.pairs.empty(), "separated bodies entered narrow phase");
    std::cout
        << "PASS: JSON, gravity, contact stack, elastic momentum, angular response, OBB ray, terrain, sweep\n";
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
