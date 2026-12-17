#pragma once
#include "math.hpp"

namespace hn {
// A strip is a set of sibling skin joints. The first joint is a kinematic pin.
// State belongs to the scene instance, never to the shared model asset.
struct StrandState {
    struct Obstacle {
        int start, end;
        V a, b;
        float radius;
    };
    struct Capsule {
        V a, b;
        float radius;
    };
    struct Chain {
        vector<int> joint, solids;
        vector<V> x, velocity, guide, last, backup;
        vector<float> length;
        int liftA = -1, liftB = -1;
        float liftL = 0, liftR = 0, total = 0, radius = 0, stiffness = 0, drag = 0, wind = 0, limit = 0;
        float phase = 0, uplift = 0;
        bool cloth = false;
    };
    struct Point {
        int strip, index;
    };
    struct Link {
        Point a, b;
        float stiffness, clearance, slack;
    };
    // Crosswise cloth seams and unilateral separation limits for overlapping locks.
    vector<Link> links;
    int contacts = 0;
    vector<Chain> chains;
    vector<Obstacle> obstacles;
    vector<Capsule> previous, next, current;
    V wind{1, 0, 0}, impulse{};
    string clip;
    int frame = -1, clipStart = 0, elapsed = 0, integrated = 0;
    bool active = true;
    void configure(const J& config, const vector<string>& names);
    void integrate(const vector<M>& input, M root, bool reset);
    void deform(vector<M>& pose, M root) const;
    J inspect() const;
};
} // namespace hn
