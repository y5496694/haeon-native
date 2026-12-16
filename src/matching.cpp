// A sampled motion database shared by gameplay, the headless server and render players.
#include "geometry.hpp"
#include <limits>
namespace hn {
struct MotionBank {
    struct Sample {
        string clip;
        float t = 0;
        V nearPath, farPath;
        vector<V> positions, velocities;
    };
    Model model;
    vector<Sample> samples;
    vector<int> joints;
    int root = 0;
    V rootAt(const string& clip, float seconds) const {
        auto& track = model.clips.at(clip);
        float len = track.duration;
        float loops = floorf(seconds / len);
        float at = seconds - loops * len;
        auto start = model.sample(clip, 0, false)[root].p;
        auto end = model.sample(clip, len, false)[root].p;
        V displacement = model.sample(clip, at, false)[root].p - start + (end - start) * loops;
        displacement.y = 0;
        return displacement;
    }
    Sample features(const string& clip, float t, bool paths) const {
        Sample sample;
        sample.clip = clip;
        sample.t = t;
        auto curr = model.pose(clip, t), next = model.pose(clip, t + 1.f / 60);
        for (int node : joints) {
            auto a = curr.at(node).p - curr[root].p, b = next.at(node).p - next[root].p;
            sample.positions.push_back(a);
            sample.velocities.push_back((b - a) * 60);
        }
        if (paths) {
            auto here = rootAt(clip, t);
            sample.nearPath = rootAt(clip, t + .2f) - here;
            sample.farPath = rootAt(clip, t + .6f) - here;
        }
        return sample;
    }
    MotionBank(const fs::path& path, const J& setup) {
        Scene reader;
        reader.materials.emplace_back();
        auto asset = reader.loadModel(path, "rig");
        model.nodes = std::move(asset.nodes);
        model.clips = std::move(asset.clips);
        root = setup.integer("root");
        require(model.nodes.at(root).parent == -1 && !model.nodes[root].fixed,
                "Expected an animated root node");
        for (auto& bone : setup.at("joints").items()) {
            int k = int(bone.real());
            require(size_t(k) < model.nodes.size(), "Unknown motion feature node");
            joints.push_back(k);
        }
        int stride = setup.integer("stride", 4);
        for (auto& name : setup.at("clips").items()) {
            auto clip = name.text();
            float duration = model.clips.at(clip).duration;
            require(duration > 0 && duration < 3600 && stride > 0, "Invalid motion duration or stride");
            for (int frame = 0; frame / 60.f < duration; frame += stride) {
                require(samples.size() < 50000, "Motion database exceeds 50000 samples");
                samples.push_back(features(clip, frame / 60.f, true));
            }
        }
        require(!samples.empty(), "Empty motion database");
    }
};
MotionBank& World::motionBank(const Entity& e) {
    auto& config = e.spec->at("motionSet");
    require(config.object(), "Model has no motionSet");
    auto assetName = e.spec->str("asset");
    string key = assetName + "|" + config.dump();
    auto& bank = banks[key];
    if (!bank) bank = std::make_shared<MotionBank>(asset(assetName), config);
    return *bank;
}
void World::match(Entity& e, const J& request) {
    const auto& prior = travel.at(e.id);
    require(!prior.has("path") || size_t(prior.integer("index")) >= prior.at("path").size(),
            "Finish navigation before driving a motion");
    auto& bank = motionBank(e);
    auto& settings = e.spec->at("motionSet");
    V velocity = vec(request.at("velocity")), future = vec(request.at("future"), velocity);
    velocity.y = future.y = 0;
    auto current = bank.features(
        e.clip, (frame - e.clipStart) / 60.f * e.anim.num("rate", 1) + e.anim.num("offset"), false);
    const MotionBank::Sample* best = nullptr;
    float lowest = std::numeric_limits<float>::infinity();
    for (auto& s : bank.samples) {
        float path = (s.nearPath - velocity * .2f).sq() + (s.farPath - velocity * .2f - future * .4f).sq();
        float pose = 0, speed = 0;
        for (size_t i = 0; i < s.positions.size(); i++) {
            pose += (s.positions[i] - current.positions[i]).sq();
            speed += (s.velocities[i] - current.velocities[i]).sq();
        }
        float inv = 1.f / float(s.positions.size());
        pose *= inv;
        speed *= inv;
        float cost = path * settings.num("trajectoryWeight", 4) + pose * settings.num("poseWeight", .6f) +
                     speed * settings.num("velocityWeight", .016f);
        if (cost < lowest) {
            lowest = cost;
            best = &s;
        }
    }
    require(best != nullptr, "No motion match");
    V origin = e.pos;
    action(J{{"op", "clip"}, {"id", e.id}, {"clip", best->clip}, {"fade", request.integer("fade", 9)}});
    e.anim["offset"] = best->t;
    e.anim["match"] = J{{"cost", lowest},
                        {"candidates", bank.samples.size()},
                        {"root", bank.root},
                        {"velocity", velocity.json()},
                        {"future", future.json()},
                        {"origin", origin.json()},
                        {"drive", request.yes("drive", true)}};
}
void World::driveMotion(Entity& e) {
    auto& motion = e.anim.at("match");
    auto& bank = motionBank(e);
    float at = e.anim.num("offset");
    e.pos = vec(motion.at("origin"));
    if (motion.yes("drive")) {
        V d = bank.rootAt(e.clip, at + (frame - e.clipStart) / 60.f) - bank.rootAt(e.clip, at);
        e.pos += e.rot * (d * vec(e.spec->at("scale"), one));
    }
}
// Project onto the nearest authored triangle, including edges outside the hull.
// Ties resolve in authoring order. Mix in point-index order on both sides of a seam.
void World::blendSpace(Entity& e, const J& req) {
    const auto& space = e.spec->at("blendSpace");
    require(space.object(), "Missing blendSpace");
    auto& route = travel.at(e.id);
    require(size_t(route.integer("index")) >= route.at("path").size(), "Finish navigation before blending");
    auto& bank = motionBank(e);
    auto& pts = space.at("points");
    double x = req.at("input")[0].real(), y = req.at("input")[1].real();
    double best = std::numeric_limits<double>::infinity();
    std::map<int, double> selected;
    for (auto& face : space.at("faces").items()) {
        int id[3];
        double px[3], py[3];
        for (int i = 0; i < 3; i++) {
            id[i] = int(face[i].real());
            auto& p = pts[id[i]].at("at");
            px[i] = p[0].real();
            py[i] = p[1].real();
        }
        double a = px[1] - px[0], b = py[1] - py[0], c = px[2] - px[0], d = py[2] - py[0];
        double det = a * d - b * c;
        require(std::abs(det) > 1e-9, "Degenerate blend face");
        double u = ((x - px[0]) * d - (y - py[0]) * c) / det, v = ((y - py[0]) * a - (x - px[0]) * b) / det;
        if (u >= 0 && v >= 0 && u + v <= 1) {
            selected = {{id[0], 1 - u - v}, {id[1], u}, {id[2], v}};
            break;
        }
        for (int i = 0; i < 3; i++) {
            int j = (i + 1) % 3;
            double dx = px[j] - px[i], dy = py[j] - py[i];
            double t = std::clamp(((x - px[i]) * dx + (y - py[i]) * dy) / (dx * dx + dy * dy), 0., 1.);
            double ex = px[i] + t * dx - x, ey = py[i] + t * dy - y;
            double distance = ex * ex + ey * ey;
            if (distance < best) {
                best = distance;
                selected = {{id[i], 1 - t}, {id[j], t}};
            }
        }
    }
    J weights = J::list();
    double phase = 0, period = 0, maximum = 0;
    string dominant;
    if (e.anim.has("blend")) phase = blendPhase(e.anim.at("blend"), frame - e.clipStart);
    if (req.has("phase")) phase = req.at("phase").real();
    for (auto& [i, w] : selected) {
        if (w <= 0) continue;
        auto name = pts[i].str("clip");
        float seconds = bank.model.clips.at(name).duration;
        require(seconds >= 1.f / 60 && seconds < 3600, "Invalid blend clip duration");
        weights.push(J{{"clip", name}, {"weight", w}, {"seconds", seconds}});
        period += w * seconds * 60.;
        if (w > maximum) {
            dominant = name;
            maximum = w;
        }
    }
    require(maximum > 0, "Empty blend space");
    // Authored integral frame lengths can acquire a small binary glTF rounding error.
    if (std::abs(period - std::round(period)) < 1e-5) period = std::round(period);
    action(J{{"op", "clip"}, {"id", e.id}, {"clip", dominant}});
    e.anim["blend"] = J{{"weights", weights},
                        {"start", frame},
                        {"root", bank.root},
                        {"phase", phase - std::floor(phase)},
                        {"period", period},
                        {"origin", e.pos.json()},
                        {"drive", req.yes("drive", true)},
                        {"input", req.at("input")}};
}
void World::driveBlend(Entity& e) {
    auto& ctl = e.anim.at("blend");
    e.pos = vec(ctl.at("origin"));
    if (!ctl.yes("drive")) return;
    auto& bank = motionBank(e);
    double to = blendPhase(ctl, frame - e.clipStart), from = ctl.at("phase").real();
    V delta{};
    for (auto& row : ctl.at("weights").items()) {
        auto name = row.str("clip");
        auto duration = row.num("seconds");
        delta += (bank.rootAt(name, float(to * duration)) - bank.rootAt(name, float(from * duration))) *
                 row.num("weight");
    }
    e.pos += e.rot * (delta * vec(e.spec->at("scale"), one));
}
void World::blendEvents() {
    // Evaluate once on authoritative ticks. Rebuilding a scene or consuming a
    // remote snapshot must never fire a cue. Queue before rules can change clips.
    vector<std::pair<string, string>> cues;
    for (auto& [id, e] : entities) {
        if (!e.loaded || !e.anim.has("blend")) continue;
        driveBlend(e);
        auto& ctl = e.anim.at("blend");
        double lo = blendPhase(ctl, frame - e.clipStart - 1), hi = blendPhase(ctl, frame - e.clipStart);
        for (double n = std::floor(lo); n <= std::floor(hi); ++n)
            for (auto& m : e.spec->at("blendSpace").at("markers").items()) {
                double at = n + m.at("phase").real();
                if (at > lo && at <= hi) cues.emplace_back(m.str("event"), id);
            }
    }
    for (auto& [event, id] : cues)
        trigger(event, id);
}
} // namespace hn
