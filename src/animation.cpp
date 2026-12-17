#include "geometry.hpp"
#include <functional>
namespace hn {
namespace {
F4 hermite(F4 a, F4 out, F4 b, F4 in, float t, float span) {
    float c = t * t * (3 - 2 * t), d = t * (t - 1) * (t - 1) * span, e = t * t * (t - 1) * span;
    return {mix(a.xyz(), b.xyz(), c) + out.xyz() * d + in.xyz() * e,
            a.w * (1 - c) + b.w * c + out.w * d + in.w * e};
}
Q alignVectors(V from, V to) {
    from = from.unit();
    to = to.unit();
    float d = std::clamp(dot(from, to), -1.f, 1.f);
    if (d < -.99999f) return Q::axis(cross(from, fabsf(from.y) < .95f ? up : right).unit(), pi);
    return Q{cross(from, to), 1 + d}.unit();
}
} // namespace
vector<NodePose> Model::sample(const string& name, float time, bool loop) const {
    auto frame = nodes;
    if (name.empty()) return frame;
    auto& clip = clips.at(name);
    float current =
        loop && clip.duration > 0 ? fmodf(time, clip.duration) : std::clamp(time, 0.f, clip.duration);
    for (auto& t : clip.tracks) {
        auto& node = frame.at(t.node);
        auto it = std::upper_bound(t.time.begin(), t.time.end(), current);
        size_t a = it == t.time.begin() ? 0 : size_t(it - t.time.begin() - 1),
               b = std::min(t.time.size() - 1, a + 1);
        float span = t.time[b] - t.time[a];
        float u = a == b || t.step ? 0 : sat((current - t.time[a]) / std::max(1e-8f, span));
        F4 x = t.values[a], y = t.values[b];
        if (t.cubic) {
            x = hermite(t.values[3 * a + 1], t.values[3 * a + 2], t.values[3 * b + 1], t.values[3 * b], u,
                        span);
            y = x;
            u = 0;
        }
        if (t.channel >= 0)
            node.morph.at(t.channel) = x.x * (1 - u) + y.x * u;
        else if (t.prop == "rotation")
            node.rot = slerp(Q{x.xyz(), x.w}.unit(), Q{y.xyz(), y.w}.unit(), u);
        else if (t.prop == "translation")
            node.p = mix(x.xyz(), y.xyz(), u);
        else
            node.scale = mix(x.xyz(), y.xyz(), u);
    }
    return frame;
}
vector<M> Model::pose(const string& name, float time, const J& anim, int tick,
                      vector<NodePose>* resolved) const {
    auto base = sample(name, time * anim.num("rate", 1) + anim.num("offset"), anim.yes("loop", true));
    auto affected = [&](int j, int root) {
        if (root < 0) return true;
        for (size_t k = 0; k < nodes.size() && j >= 0; k++, j = nodes.at(j).parent)
            if (j == root) return true;
        return false;
    };
    auto blend = [&](const vector<NodePose>& layer, int mask, float weight, bool add) {
        for (int j = 0; j < int(base.size()); j++)
            if (affected(j, mask)) {
                auto& a = base[j];
                auto& b = layer[j];
                for (size_t k = 0; k < a.morph.size(); k++) {
                    float basis = add ? nodes[j].morph[k] : a.morph[k];
                    a.morph[k] += (b.morph[k] - basis) * weight;
                }
                if (nodes[j].fixed) continue;
                if (add) {
                    a.p += (b.p - nodes[j].p) * weight;
                    a.scale += (b.scale - nodes[j].scale) * weight;
                    a.rot = (a.rot * slerp(Q{}, nodes[j].rot.inverse() * b.rot, weight)).unit();
                } else {
                    a.p = mix(a.p, b.p, weight);
                    a.scale = mix(a.scale, b.scale, weight);
                    a.rot = slerp(a.rot, b.rot, weight);
                }
            }
    };
    if (anim.has("blend")) {
        auto& ctl = anim.at("blend");
        auto& rows = ctl.at("weights");
        double phase = blendPhase(ctl, tick - ctl.integer("start"));
        float t = float(phase - std::floor(phase));
        float total = 0;
        for (auto& row : rows.items()) {
            float w = row.num("weight");
            auto layer = sample(row.str("clip"), t * row.num("seconds"), true);
            if (total == 0)
                base = std::move(layer);
            else
                blend(layer, -1, w / (total + w), false);
            total += w;
        }
    }
    auto& prev = anim.at("from");
    float fade = anim.num("fade") / 60;
    if (fade > time && prev.object()) {
        float at = std::max(0, tick - prev.integer("frame")) / 60.f * prev.num("rate", 1) + prev.num("offset");
        blend(sample(prev.str("name"), at, prev.yes("loop", true)), -1, 1 - smooth(sat(time / fade)), false);
    }
    auto& layer = anim.at("layer");
    if (layer.has("clip")) {
        int root = layer.integer("root", -1);
        require(root < int(nodes.size()), "Layer joint missing");
        blend(sample(layer.str("clip"), (tick - layer.integer("start")) / 60.f * layer.num("rate", 1),
                     layer.yes("loop", true)),
              root, layer.num("weight", 1), layer.yes("additive"));
    }
    if (anim.has("match") || anim.has("blend")) {
        int root = anim.at(anim.has("blend") ? "blend" : "match").integer("root");
        base.at(root).p.x = nodes.at(root).p.x;
        base.at(root).p.z = nodes.at(root).p.z;
    }
    for (const auto& [_, control] : anim.at("morph").fields()) {
        auto& weights = base.at(control.integer("node")).morph;
        require(size_t(control.integer("index")) < weights.size(), "Morph target index out of range");
        auto& value = weights[control.integer("index")];
        float fade = control.num("fade");
        float t = fade > 0 ? smooth(sat(float(tick - control.integer("start")) / fade)) : 1.f;
        value += t * (control.num("weight") - value);
    }
    vector<M> poses(nodes.size());
    vector<int> visited(nodes.size());
    std::function<void(size_t, int)> visit = [&](size_t i, int depth) {
        if (visited.at(i) == 2) return;
        require(!visited[i] && depth < 256, "Invalid model hierarchy");
        visited[i] = 1;
        auto& n = base[i];
        M local = n.fixed ? n.matrix : M::pose(n.p, n.rot, n.scale);
        if (n.parent >= 0) {
            visit(n.parent, depth + 1);
            local = poses.at(n.parent) * local;
        }
        poses[i] = local;
        visited[i] = 2;
    };
    for (size_t i = 0; i < base.size(); i++)
        visit(i, 0);
    for (auto& [_, ik] : anim.at("ik").fields()) {
        int a = ik.integer("root"), b = ik.integer("mid"), c = ik.integer("tip");
        require(nodes.at(c).parent == b && nodes.at(b).parent == a, "IK requires a contiguous chain");
        V start = poses.at(a).p, elbow = poses.at(b).p, end = poses.at(c).p;
        V goal = mix(end, vec(ik.at("target")), ik.num("weight", 1));
        float l1 = (elbow - start).len(), l2 = (end - elbow).len();
        if (std::min(l1, l2) < 1.e-5f || (goal - start).sq() < 1.e-10f) continue;
        float distance = std::clamp((goal - start).len(), fabsf(l1 - l2) + 1e-6f, l1 + l2 - 1e-6f);
        V axis = (goal - start).unit(), pole = vec(ik.at("pole"), elbow) - start;
        V side = (pole - axis * dot(axis, pole)).unit();
        if (side.sq() < .9f) side = cross(axis, fabsf(axis.y) < .9f ? up : right).unit();
        float x = (distance * distance + l1 * l1 - l2 * l2) / (2 * distance);
        V bend = start + axis * x + side * sqrtf(std::max(0.f, l1 * l1 - x * x));
        auto rotate = [&](int root, Q rotation) {
            V pivot = poses[root].p;
            for (int j = 0; j < int(nodes.size()); j++)
                if (affected(j, root)) {
                    M& m = poses[j];
                    m.p = pivot + rotation * (m.p - pivot);
                    m.x = rotation * m.x;
                    m.y = rotation * m.y;
                    m.z = rotation * m.z;
                }
        };
        rotate(a, alignVectors(elbow - start, bend - start));
        rotate(b, alignVectors(poses[c].p - poses[b].p, start + axis * distance - poses[b].p));
    }
    if (resolved) *resolved = std::move(base);
    return poses;
}
#include "secondary.inl"
J Scene::skeleton(World& w, const string& id, const J& anchors) const {
    const auto& e = w.entity(id);
    auto& model = models.at(e.spec->str("asset"));
    vector<NodePose> resolved;
    auto pose = model.pose(e.clip, (w.frame - e.clipStart) / 60.f, e.anim, w.frame, &resolved);
    follow(model, e, w.frame, pose);
    if (anchors.object()) {
        // Query only named sockets, including any offset along the weapon.
        J out = J::obj();
        for (auto& [tag, socket] : anchors.fields()) {
            auto name = socket.str("joint");
            size_t j = 0;
            while (j < model.nodes.size() && model.nodes[j].name != name) ++j;
            require(!name.empty() && j < pose.size(), "Unknown anchor joint");
            out[tag] = (e.transform() * (pose[j] * vec(socket.at("offset")))).json();
        }
        return out;
    }
    J shapes = J::list();
    for (int i = 0; i < int(resolved.size()); i++)
        for (int j = 0; j < int(resolved[i].morph.size()); j++)
            shapes.push(
                J{{"node", i}, {"index", j}, {"name", resolved[i].names[j]}, {"weight", resolved[i].morph[j]}});
    J joints = J::list();
    for (int i = 0; i < int(pose.size()); i++)
        joints.push(J{{"index", i},
                      {"name", model.nodes[i].name},
                      {"parent", model.nodes[i].parent},
                      {"localToModel", pose[i].p.json()},
                      {"world", (e.transform() * pose[i].p).json()}});
    J result = {{"id", id},       {"clip", e.clip},   {"elapsed", w.frame - e.clipStart},
                {"anim", e.anim}, {"joints", joints}, {"morphs", shapes}};
    if (e.anim.has("blend")) {
        double phase = blendPhase(e.anim.at("blend"), w.frame - e.clipStart);
        result["phase"] = phase - std::floor(phase);
    }
    return result;
}
} // namespace hn
