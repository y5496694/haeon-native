// Included in animation.cpp after the pose sampler, in the hn namespace.
namespace {
V capped(V x, float length) {
    return x.sq() > length * length ? x.unit() * length : x;
}
V toLocal(const M& m, V v) {
    float d = dot(m.x, cross(m.y, m.z));
    if (fabsf(d) < 1.e-9f) return {};
    return V{dot(v, cross(m.y, m.z)), dot(v, cross(m.z, m.x)), dot(v, cross(m.x, m.y))} / d;
}
} // namespace
void StrandState::configure(const J& config, const vector<string>& names) {
    std::map<string, int> index;
    for (int i = 0; i < int(names.size()); ++i)
        index[names[i]] = i;
    auto lookup = [&](const string& id) {
        require(index.contains(id), "Missing secondary motion joint: " + id);
        return index.at(id);
    };
    require(config.at("capsules").size() <= 32 && config.at("strips").size() <= 256, "Secondary rig too large");
    for (const auto& s : config.at("capsules").items()) {
        obstacles.push_back({lookup(s.str("a")), lookup(s.str("b")), vec(s.at("offsetA")), vec(s.at("offsetB")),
                             std::clamp(s.num("r"), .0001f, 5.f)});
    }
    std::set<int> occupied;
    for (const auto& s : config.at("strips").items()) {
        Chain c;
        c.phase = chains.size() * .867f;
        require(s.at("nodes").size() >= 2 && s.at("nodes").size() <= 64, "Bad strip size");
        for (const auto& n : s.at("nodes").items()) {
            int i = lookup(n.text());
            require(occupied.insert(i).second, "Secondary joints must be unique");
            c.joint.push_back(i);
        }
        for (const auto& t : s.at("contact").items()) {
            int i = int(t.real(-1));
            require(i >= 0 && i < int(obstacles.size()), "Bad contact index");
            c.solids.push_back(i);
        }
        if (s.has("lift")) {
            auto& l = s.at("lift");
            c.liftA = lookup(l[0].text());
            c.liftB = lookup(l[1].text());
            c.liftL = l[2].f();
            c.liftR = l[3].f();
        }
        const auto& p = s.at("tuning");
        c.stiffness = std::clamp(p[0].f(), 2.f, 50.f);
        c.drag = std::clamp(p[1].f(), 2.f, 35.f);
        c.wind = std::clamp(p[2].f(), 0.f, 5.f);
        c.radius = std::clamp(p[3].f(), 0.f, .35f);
        c.limit = std::clamp(p[4].f(), .04f, .72f);
        c.uplift = s.num("buoyancy", 6);
        c.cloth = s.yes("cloth");
        size_t n = c.joint.size();
        c.x.resize(n);
        c.last.resize(n);
        c.velocity.resize(n);
        c.guide.resize(n);
        c.backup.resize(n);
        c.length.resize(n);
        chains.push_back(std::move(c));
    }
    if (config.has("links")) {
        const auto& records = config.at("links");
        require(records.size() <= 8192, "Too many secondary constraints");
        std::map<int, Point> endpoints;
        for (int c = 0; c < int(chains.size()); ++c)
            for (int j = 1; j < int(chains[c].joint.size()); ++j)
                endpoints[chains[c].joint[j]] = {c, j};
        auto point = [&](const string& id) {
            int joint = lookup(id);
            require(endpoints.contains(joint), "Expected movable strip point: " + id);
            return endpoints.at(joint);
        };
        for (const auto& pair : records.items()) {
            auto left = point(pair.str("a")), right = point(pair.str("b"));
            require(left.strip != right.strip, "Link must join two different strips");
            links.push_back({left, right, std::clamp(pair.num("stiffness", .25f), 0.f, 1.f),
                             std::clamp(pair.num("clearance"), 0.f, .6f),
                             std::clamp(pair.num("slack", .07f), 0.f, .6f)});
        }
    }
    current.resize(obstacles.size());
    previous = current;
    next = current;
}
void StrandState::integrate(const vector<M>& input, M root, bool reset) {
    auto bone = [&](int i) { return root * input.at(i); };
    float scale = std::max(root.y.len(), .0001f);
    for (size_t j = 0; j < obstacles.size(); ++j) {
        auto& hit = obstacles[j];
        next[j] = {bone(hit.start) * hit.a, bone(hit.end) * hit.b, hit.radius * scale};
    }
    for (auto& c : chains) {
        auto anchor = bone(c.joint.front());
        Q lift;
        if (c.liftA >= 0) {
            float h = std::max(-dot(anchor.z.unit(), bone(c.liftA).y.unit()) * c.liftL,
                               -dot(anchor.z.unit(), bone(c.liftB).y.unit()) * c.liftR);
            lift = Q::axis(anchor.x.unit(), -std::max(0.f, h));
        }
        c.total = 0;
        for (size_t i = 0; i < c.joint.size(); ++i) {
            V p = anchor.p + lift * (bone(c.joint[i]).p - anchor.p);
            c.guide[i] = p;
            if (i) c.total += c.length[i] = (p - c.guide[i - 1]).len();
        }
        if (reset || (c.last[0] - anchor.p).len() > scale * .69f) {
            c.x = c.last = c.guide;
            std::fill(c.velocity.begin(), c.velocity.end(), V{});
        }
    }
    if (reset) previous = next;
    constexpr int steps = 3;
    constexpr float dt = 1.f / (steps * 60.f);
    contacts = 0;
    for (int sub = 0; sub < steps; ++sub) {
        float u = float(sub + 1) / steps, t = (elapsed * steps + sub) * dt;
        for (size_t j = 0; j < current.size(); ++j)
            current[j] = {mix(previous[j].a, next[j].a, u), mix(previous[j].b, next[j].b, u), next[j].radius};
        V stream = wind * (6.7f + 3.6f * sinf(3.86f * t) + 2.1f * cosf(6.5f * t)) + impulse;
        for (auto& c : chains) {
            auto& x = c.x;
            c.backup = x;
            int n = int(x.size()) - 1;
            auto target = [&](int i) { return mix(c.last[i], c.guide[i], u); };
            x[0] = target(0);
            for (int i = 1; i <= n; ++i) {
                float w = float(i) / n;
                float a = c.phase + 3.21f * t - 4.6f * w;
                V air = stream + V{2.9f * cosf(a), 5.3f * sinf(4.64f * t - 3.2f * w + .38f * c.phase),
                                   4.4f * cosf(a) + 1.7f * sinf(5.7f * t + w)};
                V gravity = {0, -9.81f + c.uplift, 0};
                V accel = (air * c.wind + gravity) * scale +
                          (target(i) - x[i]) * (c.stiffness * c.stiffness * (1.75f - .95f * w));
                c.velocity[i] = c.velocity[i] * expf(-dt * c.drag) + accel * dt;
                x[i] += c.velocity[i] * dt;
                x[i] = target(i) + capped(x[i] - target(i), c.total * c.limit * w);
            }
        }
        // Predict every point before coupling adjacent panels. Project seams before
        // the final length pass so the vertical strips cannot acquire stretch.
        for (int pass = 0; pass < 4; ++pass) {
            for (auto& link : links) {
                auto& a = chains[link.a.strip];
                auto& b = chains[link.b.strip];
                const int i = link.a.index, j = link.b.index;
                V relative = a.x[i] - b.x[j];
                float distance = relative.len();
                const V rest = mix(a.last[i] - b.last[j], a.guide[i] - b.guide[j], u);
                float width = rest.len(), goal = width;
                if (link.clearance > 0.f) {
                    goal = std::min(.86f * width, link.clearance * scale);
                    if (distance >= goal) continue;
                    ++contacts;
                } else {
                    goal = std::clamp(distance, width * (1 - link.slack), width * (1 + link.slack));
                    if (fabsf(distance - goal) < 1.e-7f) continue;
                }
                V dir = distance < 1.e-6f ? rest.unit() : relative / distance;
                V shift = capped(dir * ((distance - goal) * link.stiffness * .5f), scale * .008f);
                a.x[i] -= shift;
                b.x[j] += shift;
            }
            for (auto& c : chains) {
                auto& x = c.x;
                int n = int(x.size()) - 1;
                auto target = [&](int i) { return mix(c.last[i], c.guide[i], u); };
                for (int i = n; i > 1; --i) {
                    V line = x[i] - x[i - 1];
                    V d = (line - line.unit() * c.length[i]) * .46f;
                    x[i] -= d;
                    x[i - 1] += d;
                }
                for (int i = 1; i <= n; ++i) {
                    V p = x[i];
                    for (int id : c.solids) {
                        auto& obstacle = current[id];
                        V axis = obstacle.b - obstacle.a;
                        V nearest =
                            obstacle.a + axis * sat(dot(p - obstacle.a, axis) / std::max(1.e-10f, axis.sq()));
                        float r = obstacle.radius + scale * c.radius;
                        if ((p - nearest).sq() < r * r) p = nearest + (p - nearest).unit() * r;
                    }
                    V axis = (target(i) - target(i - 1)).unit();
                    V direction = (axis + capped((p - x[i - 1]).unit() - axis, c.limit * 1.6f)).unit();
                    if (pass == 3) {
                        V old = (c.backup[i] - c.backup[i - 1]).unit();
                        direction = (old + capped(direction - old, dt * (c.cloth ? 10.1f : 15.2f))).unit();
                    }
                    x[i] = x[i - 1] + direction * c.length[i];
                }
            }
        }
        for (auto& c : chains) {
            for (size_t i = 1; i < c.x.size(); ++i)
                c.velocity[i] = capped((c.x[i] - c.backup[i]) / dt, scale * 15.f);
        }
        impulse *= expf(-dt * 5.85f);
    }
    previous = next;
    for (auto& c : chains)
        c.last = c.guide;
    elapsed++;
    integrated += steps;
}
void StrandState::deform(vector<M>& pose, M root) const {
    // Compute each rotation from the untouched material tangent before modifying the palette.
    for (auto& c : chains) {
        vector<M> result;
        for (size_t j = 0; j < c.joint.size(); ++j) {
            size_t a = j > 0 ? j - 1 : 0, b = std::min(j + 1, c.joint.size() - 1);
            Q bend = alignVectors(pose[c.joint[b]].p - pose[c.joint[a]].p, toLocal(root, c.x[b] - c.x[a]));
            auto& m = pose[c.joint[j]];
            result.push_back({bend * m.x, bend * m.y, bend * m.z, toLocal(root, c.x[j] - root.p)});
        }
        for (size_t j = 0; j < c.joint.size(); ++j)
            pose[c.joint[j]] = result[j];
    }
}
J StrandState::inspect() const {
    float stretch = 0, offset = 0;
    for (auto& c : chains) {
        offset = std::max(offset, (c.x.back() - c.guide.back()).len());
        for (size_t i = 1; i < c.x.size(); ++i)
            stretch = std::max(stretch, fabsf((c.x[i] - c.x[i - 1]).len() - c.length[i]));
    }
    return J{{"links", links.size()},
             {"contactCorrections", active ? contacts : 0},
             {"enabled", active},
             {"chains", chains.size()},
             {"steps", integrated},
             {"wind", wind.json()},
             {"maxStretch", active ? stretch : 0.f},
             {"maxOffset", active ? offset : 0.f},
             {"frame", frame}};
}
void Scene::follow(const Model& model, const Entity& e, int tick, vector<M>& pose) const {
    if (!model.secondary.has("strips")) return;
    auto& state = motion[e.id];
    if (state.chains.empty()) {
        vector<string> names;
        for (auto& node : model.nodes)
            names.push_back(node.name);
        state.configure(model.secondary, names);
    }
    if (!state.active) {
        state.frame = tick;
        return;
    }
    int start = std::max(0, model.secondary.integer("start"));
    // Continuous cross-fades preserve the velocity of cloth and hair. A seek,
    // a missing predecessor or a hard cut still requires reinitialisation.
    const auto& prev = e.anim.at("from");
    if (prev.object() && e.anim.num("fade") > 0 && prev.str("name") == state.clip &&
        prev.integer("frame") == state.clipStart && state.frame >= start &&
        state.frame == e.clipStart && tick >= state.frame) {
        state.clip = e.clip;
        state.clipStart = e.clipStart;
    }
    bool reset = state.frame < 0 || (state.frame < start && tick != state.frame) || tick < state.frame ||
                 tick - state.frame > 1200 || state.clip != e.clip || state.clipStart != e.clipStart;
    if (reset) {
        state.clip = e.clip;
        state.clipStart = e.clipStart;
        state.frame = std::max(-1, std::min(start - 1, tick - 1));
        if (tick - state.frame > 1200) state.frame = tick - 120;
        state.elapsed = state.frame + 1;
        state.integrated = 0;
    }
    // Simulate each missing animation interval, independent of render frequency.
    if (tick > state.frame) {
        int from = std::max(state.frame + 1, std::min(tick, start));
        for (int i = from; i <= tick; ++i) {
            if (i == tick)
                state.integrate(pose, e.transform(), reset);
            else
                state.integrate(model.pose(e.clip, (i - e.clipStart) / 60.f, e.anim, i), e.transform(), reset);
            reset = false;
        }
        state.frame = tick;
    }
    state.deform(pose, e.transform());
}
J Scene::wind(World& w, const J& op) const {
    auto& e = w.entity(op.str("id"));
    require(models.contains(e.spec->str("asset")), "Wind requires a skeletal model");
    auto& model = models.at(e.spec->str("asset"));
    require(model.secondary.has("strips"), "No dynamic joints in this model");
    auto& state = motion[e.id];
    if (op.has("enabled") && op.yes("enabled") != state.active) {
        state.active = op.yes("enabled");
        state.frame = -1;
        state.impulse = {};
    }
    if (op.has("wind")) state.wind = capped(vec(op.at("wind")), 8.f);
    auto base = model.pose(e.clip, (w.frame - e.clipStart) / 60.f, e.anim, w.frame);
    auto copy = base;
    follow(model, e, w.frame, copy);
    if (state.active) {
        if (op.has("gust")) state.impulse = capped(state.impulse + vec(op.at("gust")), 150.f);
        for (int i = 0; i < std::clamp(op.integer("advance"), 0, 600); ++i)
            state.integrate(base, e.transform(), false);
    }
    return state.inspect();
}
