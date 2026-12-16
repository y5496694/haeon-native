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
} // namespace hn
