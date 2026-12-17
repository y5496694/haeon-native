#include "world.hpp"
#include <queue>
#include "cinema.hpp"
#include "gallery.hpp"
#include "circuit.hpp"
#include "plane.hpp"
#include "afterglow.hpp"

namespace hn {
static constexpr float dt = 1.f / 60;
static Q quaternion(const J& raw, V fallback) {
    if (raw.size() != 4) return Q::euler(fallback);
    // Preserve the solver's exact single-precision values across a hot restart.
    // Renormalizing a unit quaternion here can change the next contact manifold.
    Q q{vec(raw), raw[3].f()};
    return fabsf(dot(q.v, q.v) + q.w * q.w - 1.f) < 1e-6f ? q : q.unit();
}
World::World(J project, fs::path dir, const J& save) : data(std::move(project)), folder(std::move(dir)) {
    require(data.integer("format") == 1, "Unsupported scene format");
    bool restoring = save.object();
    require(!restoring || data.str("revision") == save.str("revision"), "Save revision mismatch");
    auto& w = settings();
    physics.gravity = w.num("gravity", 18);
    physics.substeps = std::clamp(w.integer("substeps", 2), 1, 16);
    physics.iterations = std::clamp(w.integer("iterations", 10), 1, 64);
    player.radius = w.num("radius", .34f);
    player.height = w.num("height", 1.78f);
    spawn = vec(save.at("spawn"), vec(w.at("spawn"), {0, 1, 6}));
    player.feet = vec(save.at("at"), spawn);
    player.velocity = vec(save.at("velocity"));
    player.grounded = save.yes("grounded");
    look(restoring ? save.at("look") : w.at("look"));
    objective = save.str("objective", data.at("hud").str("objective"));
    frame = save.integer("frame");
    won = save.yes("won");
    state = restoring ? save.at("state") : data.at("state");
    if (restoring) {
        timers = save.has("timers") ? save.at("timers") : J::obj();
        touching = save.has("touching") ? save.at("touching") : J::obj();
        fired = save.at("fired");
        inside = save.at("inside");
        travel = save.at("travel");
        shot = save.at("camera");
        loops = save.at("loops");
        for (auto& [id, db] : loops.fields())
            sounds.push_back({id, db.f(), true, {}});
        loaded.clear();
        for (auto& id : save.at("cells").items())
            loaded.insert(id.text());
    }
    addEntities(data.at("entities"), "");
    for (auto& [key, c] : data.at("cells").fields())
        addEntities(c.at("entities"), key);
    for (auto& [name, e] : entities) {
        e.visible = !save.at("hidden").yes(name);
        if (e.dynamic >= 0 && save.at("bodies").has(name)) {
            auto& b = physics.bodies[e.dynamic];
            auto& saved = save.at("bodies").at(name);
            b.center = vec(saved.at("at"));
            b.q = quaternion(saved.at("orientation"), vec(saved.at("rot")));
            b.velocity = vec(saved.at("linear"));
            b.spin = vec(saved.at("angular"));
        }
        auto& current = save.at("clips").at(name);
        if (!current.null()) {
            e.anim = current.has("anim") ? current.at("anim") : J::obj();
            e.clip = current.str("name");
            e.clipStart = current.integer("frame");
        }
        auto& nv = travel.at(name);
        if (!nv.null()) {
            e.pos = vec(nv.at("at"));
            e.rot = Q::euler(vec(nv.at("rot")));
        }
    }
    pump(true);
    syncBodies();
    stream();
    if (data.has("plane")) {
        if (save.has("plane")) layer2 = save.at("plane");
        start2();
    }
    if (!restoring)
        trigger("start");
    else
        sequenceStep(false);
    if (data.has("circuit")) startRace();
    galleryStep({}, false);
    if (settings().yes("afterglow")) afterglow::update(*this, {}, false);
}
fs::path World::asset(const string& key) const {
    auto name = data.at("assets").str(key);
    require(name.starts_with("assets/") && name.find("..") == string::npos && name.find(':') == string::npos &&
                name.find('\\') == string::npos,
            "Invalid asset " + key);
    return folder / path(name);
}
Entity& World::entity(const string& name) {
    auto it = entities.find(name);
    require(it != entities.end(), "Unknown entity " + name);
    return it->second;
}
void World::addEntities(const J& dict, const string& cell) {
    for (auto& [id, d] : dict.fields()) {
        require(!entities.contains(id), "Duplicate id " + id);
        auto& e = entities[id];
        e.id = id;
        e.cell = cell;
        e.spec = &d;
        if (d.has("radius")) sensorIds.insert(id);
        e.pos = vec(d.at("at"));
        e.rot = Q::euler(vec(d.at("rot")));
        e.clip = d.str("clip");
        addColliders(e, d, e.pos, e.rot);
    }
}
void World::addColliders(Entity& e, const J& d, V p, Q q) {
    auto type = d.str("body", "none");
    if (type != "none") {
        Body b;
        b.id = e.id;
        b.q = q;
        b.offset = vec(d.at("offset"));
        b.center = p + q * b.offset;
        b.half = vec(d.at("hitbox"), vec(d.at("size"), one)) * .5f;
        if (!d.has("hitbox") && d.str("kind") == "ball") b.shape = Shape::sphere;
        if (!d.has("hitbox") && d.str("kind") == "terrain") {
            b.shape = Shape::terrain;
            b.terrain = std::make_shared<HeightField>(d);
        }
        if (type == "rigid") b.invMass = 1.f / d.num("mass", 1);
        b.ccd = d.yes("ccd");
        b.friction = d.num("friction", .58f);
        b.bounce = d.num("restitution", .08f);
        b.drag = d.num("drag", .025f);
        b.velocity = vec(d.at("velocity"));
        b.spin = vec(d.at("angular"));
        int id = physics.add(b);
        e.colliders.push_back(id);
        if (type == "rigid") e.dynamic = id;
    }
    for (auto& sub : d.at("parts").items())
        addColliders(e, sub, p + q * vec(sub.at("at")), q * Q::euler(vec(sub.at("rot"))));
}
void World::syncBodies() {
    for (auto& [id, e] : entities)
        if (e.dynamic >= 0) {
            auto& b = physics.bodies[e.dynamic];
            e.pos = b.center - b.q * b.offset;
            e.rot = b.q;
        }
}
void World::stream() {
    for (auto& [id, c] : data.at("cells").fields()) {
        float d = (player.feet - vec(c.at("center"))).len(), r = c.num("radius");
        for (auto p : observers)
            d = std::min(d, (p - vec(c.at("center"))).len());
        if (d <= r)
            loaded.insert(id);
        else if (d > r + c.num("margin", 8))
            loaded.erase(id);
    }
    for (auto& [id, e] : entities) {
        bool active = e.cell.empty() || loaded.contains(e.cell);
        if (active && !e.loaded) {
            animate(e);
            if (e.spec->str("kind") == "sound" && e.spec->yes("play", true))
                sounds.push_back({e.spec->str("asset"), e.spec->num("db"), e.spec->yes("loop"), id,
                                  e.spec->num("range", 60)});
        }
        if (!active && e.loaded) inside.erase(id);
        e.loaded = active;
        for (int k : e.colliders)
            physics.bodies[k].active = e.loaded && e.visible;
    }
}
void World::look(const J& a) {
    if (a.size() >= 2) {
        pitch = std::clamp(a[0].f(), -89.f, 89.f);
        yaw = std::remainder(a[1].f(), 360.f);
    }
}
Camera World::camera() const {
    if (settings().yes("afterglow")) return afterglow::camera(*this);
    Camera cam;
    cam.eye = player.feet + up * settings().num("eye", 1.61f);
    cam.fov = settings().num("fov", 68);
    cam.farPlane = settings().num("far", 750);
    Q q = Q::euler({pitch, yaw, 0});
    cam.forward = q * front;
    cam.horizontal = q * right;
    cam.vertical = q * up;
    if (data.has("circuit")) raceCamera(cam);
    auto mount = entities.find(shot.str("id"));
    if (mount != entities.end() && mount->second.loaded) {
        const auto& e = mount->second;
        cam.eye = e.pos;
        cam.forward = e.rot * front;
        cam.horizontal = e.rot * right;
        cam.vertical = e.rot * up;
        cam.fov = shot.num("fov", cam.fov);
        auto target = entities.find(shot.str("target"));
        if (target != entities.end()) {
            V f = (target->second.pos - cam.eye).unit();
            if (f.sq() > .95f) {
                cam.forward = f;
                cam.horizontal = cross(f, fabsf(f.y) > .999f ? right : up).unit();
                cam.vertical = cross(cam.horizontal, f);
            }
        }
    }
    if (shot.has("sequence")) cinemaCamera(cam);
    return cam;
}
void World::animate(Entity& e) {
    auto& d = *e.spec;
    if (d.has("animator")) {
        for (auto& transition : d.at("animator").items()) {
            bool active = true;
            for (auto& [key, value] : transition.at("when").fields())
                if (state.at(key) != value) active = false;
            if (!active) continue;
            if (e.clip != transition.str("clip")) {
                auto change = transition;
                change["op"] = "clip";
                change["id"] = e.id;
                action(change);
            }
            break;
        }
    }
    if (e.anim.has("blend")) {
        driveBlend(e);
        return;
    }
    if (e.anim.has("match")) {
        driveMotion(e);
        return;
    }
    if (e.anim.has("anchor")) e.pos = vec(e.anim.at("anchor"));
    auto& m = d.at("motion");
    if (m.null()) return;
    float t = frame * dt + m.num("phase"), phase = t / m.num("period", 4);
    e.pos = vec(d.at("at"));
    auto& path = m.at("path");
    int length = int(path.size());
    if (length) {
        float time = (phase - floorf(phase)) * length;
        int i = int(time) % length;
        e.pos += mix(vec(path[i]), vec(path[(i + 1) % length]), time - floorf(time));
    }
    e.pos.y += m.num("bob") * sinf(phase * tau);
    V rot = vec(d.at("rot")) + vec(m.at("spin")) * t;
    if (m.yes("face")) {
        auto aim = player.feet - e.pos;
        rot.y = atan2f(-aim.x, -aim.z) * deg;
    }
    e.rot = Q::euler(rot);
}
J World::route(V start, const string& goal) const {
    auto& points = data.at("navigation");
    require(points.has(goal), "Unknown waypoint " + goal);
    auto pos = [&](const string& id) { return vec(points.at(id).at("at")); };
    string src;
    float best = std::numeric_limits<float>::max();
    for (auto& [id, w] : points.fields()) {
        float d = (pos(id) - start).sq();
        if (d < best) {
            src = id;
            best = d;
        }
    }
    using Node = std::pair<float, string>;
    std::priority_queue<Node, vector<Node>, std::greater<Node>> open;
    std::map<string, float> cost;
    std::map<string, string> parent;
    open.emplace(0.f, src);
    cost[src] = 0;
    while (!open.empty()) {
        auto cur = open.top().second;
        open.pop();
        if (cur == goal) {
            A result;
            for (;;) {
                result.push_back(pos(cur).json());
                if (cur == src) break;
                cur = parent.at(cur);
            }
            std::reverse(result.begin(), result.end());
            return result;
        }
        for (auto& link : points.at(cur).at("links").items()) {
            auto to = link.text();
            float length = cost[cur] + (pos(cur) - pos(to)).len();
            if (cost.contains(to) && cost[to] <= length) continue;
            cost[to] = length;
            parent[to] = cur;
            open.emplace(length + (pos(to) - pos(goal)).len(), to);
        }
    }
    throw std::runtime_error("Unreachable waypoint " + goal);
}
void World::updateTravel() {
    vector<string> arrived;
    for (auto& [id, t] : travel.members()) {
        Entity& e = entity(id);
        size_t i = t.integer("index");
        if (!e.loaded || !e.visible || i >= t.at("path").size()) continue;
        V dest = vec(t.at("path")[i]), delta = dest - e.pos;
        if (delta.x * delta.x + delta.z * delta.z > 1e-7f) e.rot = Q::axis(up, atan2f(-delta.x, -delta.z));
        float speed = t.num("speed") * dt;
        if (delta.len() <= speed) {
            e.pos = dest;
            t["index"] = ++i;
            if (i == t.at("path").size()) arrived.push_back(id);
        } else
            e.pos += delta.unit() * speed;
        t["at"] = e.pos.json();
        t["rot"] = e.rot.angles().json();
    }
    for (auto& id : arrived)
        trigger("arrive", id);
}
void World::trigger(const string& name, const string& target, int depth) {
    require(depth < 24, "Recursive rule chain");
    for (auto& [id, r] : data.at("rules").fields()) {
        if (r.str("on") != name || r.str("target") != target || fired.has(id) ||
            frame % std::max(1, r.integer("every", 1)))
            continue;
        bool ok = true;
        for (auto& [key, value] : r.at("when").fields())
            if (state.at(key) != value) ok = false;
        if (!ok) continue;
        if (r.yes("once")) fired[id] = true;
        events.push(J{{"frame", frame}, {"rule", id}});
        if (events.size() > 128) events.elements().erase(events.elements().begin());
        for (auto& actionDef : r.at("actions").items())
            action(actionDef, depth);
    }
}
void World::action(const J& a, int depth) {
    auto op = a.str("op"), id = a.str("id"), key = a.str("key");
    if (op == "set")
        state[key] = a.at("value");
    else if (op == "add") {
        require(!state.has(key) || state.at(key).number(), "Cannot add to " + key);
        state[key] = state.at(key).real() + a.at("value").real();
    } else if (op == "enable" || op == "disable") {
        entity(id).visible = op == "enable";
        stream();
    } else if (op == "launch2d") {
        require(data.at("plane").str("mode") == "platform" && a.at("speed").number() &&
                    std::abs(a.num("speed")) <= 40,
                "launch2d needs a platform map and a vertical speed within +/-40");
        player.velocity.y = a.num("speed");
        player.grounded = false;
    } else if (op == "warp") {
        player.feet = vec(a.at("at"));
        player.velocity = {};
        player.grounded = false;
        look(a.at("look"));
        stream();
    } else if (op == "checkpoint")
        spawn = vec(a.at("at"), player.feet);
    else if (op == "message") {
        message = a.str("text");
        messageUntil = frame + int(60 * a.num("seconds", 2.4f));
    } else if (op == "objective")
        objective = a.str("text");
    else if (op == "emit" || op == "event")
        trigger(a.str("event"), a.str("target"), depth + 1);
    else if (op == "sound") {
        auto name = a.str("asset");
        asset(name);
        if (a.yes("loop")) loops[name] = a.num("db");
        sounds.push_back({name, a.num("db"), a.yes("loop"), {}});
    } else if (op == "morph") {
        auto& e = entity(id);
        require(e.spec->str("kind") == "model", "Morph requires a model");
        string name = std::to_string(a.integer("node")) + "/" + std::to_string(a.integer("index"));
        if (a.has("weight")) {
            auto control = a;
            control["start"] = frame;
            e.anim["morph"][name] = std::move(control);
        } else if (e.anim.has("morph"))
            e.anim["morph"].erase(name);
    } else if (op == "layer" || op == "ik") {
        auto& e = entity(id);
        require(e.spec->str("kind") == "model", "Rig operation requires a model");
        if (op == "layer") {
            if (!a.has("clip") || a.num("weight", 1) == 0)
                e.anim.erase("layer");
            else {
                e.anim["layer"] = a;
                e.anim["layer"]["start"] = frame;
            }
        } else {
            auto root = std::to_string(a.integer("root"));
            if (a.num("weight", 1) == 0) {
                if (e.anim.has("ik")) e.anim["ik"].erase(root);
            } else
                e.anim["ik"][root] = a;
        }
    } else if (op == "blend") {
        blendSpace(entity(id), a);
    } else if (op == "match") {
        match(entity(id), a);
    } else if (op == "clip") {
        auto& e = entity(id);
        require(e.spec->str("kind") == "model", "Clip needs a model");
        if (a.integer("fade") > 0)
            e.anim["from"] = J{{"name", e.clip},
                               {"frame", e.clipStart},
                               {"offset", e.anim.num("offset")},
                               {"rate", e.anim.num("rate", 1)},
                               {"loop", e.anim.yes("loop", true)}};
        else
            e.anim.erase("from");
        if (e.anim.has("match") || e.anim.has("blend")) e.anim["anchor"] = e.pos.json();
        e.anim.erase("match");
        e.anim.erase("blend");
        e.anim.erase("offset");
        e.anim["rate"] = a.num("rate", 1);
        e.anim["loop"] = a.yes("loop", true);
        e.anim["fade"] = a.integer("fade");
        e.clip = a.str("clip");
        e.clipStart = frame;
    } else if (op == "impulse" || op == "velocity") {
        auto& e = entity(id);
        require(e.loaded && e.dynamic >= 0, "Expected loaded rigid body " + id);
        auto& b = physics.bodies[e.dynamic];
        if (op == "impulse")
            b.impulse(vec(a.at("vector")), vec(a.at("at"), b.center));
        else {
            b.velocity = vec(a.at("vector"));
            b.spin = vec(a.at("angular"), b.spin);
        }
    } else if (op == "place") {
        auto& e = entity(id);
        require(!e.spec->has("motion") && (e.colliders.empty() || e.dynamic >= 0),
                "Cannot place static geometry or scripted motion");
        e.anim.erase("match");
        e.anim.erase("blend");
        e.anim.erase("offset");
        e.anim.erase("anchor");
        e.pos = vec(a.at("at"));
        if (a.has("rot")) e.rot = Q::euler(vec(a.at("rot")));
        travel[id] = J{{"at", e.pos.json()}, {"rot", e.rot.angles().json()}, {"path", J::list()}};
        if (e.dynamic >= 0) {
            auto& b = physics.bodies[e.dynamic];
            b.center = e.pos + e.rot * b.offset;
            b.q = e.rot;
            travel.erase(id);
        }
    } else if (op == "after")
        timers[a.str("event")] = frame + a.integer("frames");
    else if (op == "cancel")
        timers.erase(a.str("event"));
    else if (op == "sequence") {
        playSequence(a, depth);
        galleryStep({}, false);
    } else if (op == "actor2d" || op == "tile2d")
        edit2(a);
    else if (op == "camera") {
        stopSequence();
        if (!id.empty()) entity(id);
        if (a.has("target")) entity(a.str("target"));
        shot = a;
    } else if (op == "navigate") {
        auto& e = entity(id);
        require(e.loaded && e.colliders.empty() && !e.spec->has("motion"), "Cannot navigate " + id);
        e.anim.erase("match");
        e.anim.erase("blend");
        e.anim.erase("offset");
        e.anim.erase("anchor");
        travel[id] = J{{"speed", a.num("speed")},
                       {"at", e.pos.json()},
                       {"rot", e.rot.angles().json()},
                       {"index", 0},
                       {"path", route(e.pos, a.str("to"))}};
    } else if (op == "win")
        won = true;
    else if (op == "look")
        look(a.at("look"));
    else if (op == "pause")
        paused = a.yes("value");
    else if (op == "hud")
        hud = a.yes("value");
    else
        throw std::runtime_error("Unknown operation " + op);
}
void World::sensors(bool use) {
    float dist = 1e30f;
    string target;
    prompt.clear();
    for (auto& id : sensorIds) {
        auto& e = entities.at(id);
        if (!e.loaded) continue;
        auto& spec = *e.spec;
        float d = (e.pos - player.feet - up * (player.height * .48f)).len();
        if (e.visible && d <= spec.num("radius")) {
            if (!inside.has(id)) {
                inside[id] = true;
                trigger("enter", id);
            }
            if (e.visible && spec.has("prompt") && d < dist) {
                dist = d;
                target = id;
                prompt = spec.str("prompt");
            }
        } else if (inside.has(id)) {
            inside.erase(id);
            trigger("exit", id);
        }
    }
    if (use && !target.empty()) {
        trigger("use", target);
        if (!entity(target).visible) prompt.clear();
    }
}
void World::tick(Input input) {
    if (won) return;
    pump();
    if (!ready(player.feet)) return;
    ++frame;
    if (settings().yes("afterglow")) {
        afterglow::update(*this, input, true);
        return;
    }
    if (shot.has("sequence") && sequence().yes("lock", true)) {
        if (input.use) stopSequence();
        input = {};
    }
    blendEvents();
    vector<string> due;
    for (auto& [name, deadline] : timers.fields())
        if (deadline.real() <= frame) due.push_back(name);
    for (auto& name : due) {
        timers.erase(name);
        trigger(name);
    }
    for (auto& button : input.buttons) {
        require(data.at("bindings").has(button), "Unknown binding " + button);
        trigger(data.at("bindings").str(button));
    }
    physics.step(dt);
    syncBodies();
    moveAvatar(input);
    J current = J::obj();
    for (auto& contact : physics.contacts) {
        const auto& a = physics.bodies[contact.a].id;
        const auto& b = physics.bodies[contact.b].id;
        auto pair = a < b ? a + "/" + b : b + "/" + a;
        if (!current.has(pair) && !touching.has(pair)) {
            trigger("contact", a);
            trigger("contact", b);
        }
        current[pair] = true;
    }
    touching = std::move(current);
    stream();
    for (auto& [id, e] : entities)
        if (e.loaded && !e.anim.has("blend")) animate(e);
    updateTravel();
    sequenceStep(true);
    if (!data.has("plane")) sensors(input.use);
    galleryStep(input, true);
    trigger("tick");
}
void World::moveAvatar(const Input& input) {
    if (data.has("circuit")) return drive(input);
    if (data.has("plane")) return move2(input);
    bool wasGrounded = player.grounded;
    V dir = Q::axis(up, yaw * rad) * V{input.side, 0, -input.forward};
    if (dir.sq() > 1) dir = dir.unit();
    float speed = settings().num("speed", 5.2f) * (input.sprint ? settings().num("sprint", 1.7f) : 1);
    physics.move(player, dir * speed, input.jump, settings().num("jump", 7), dt);
    if (!wasGrounded && player.grounded) trigger("land");
    if (wasGrounded && input.jump) trigger("jump");
    if (player.feet.y < settings().num("kill_y", -12)) {
        player.feet = spawn;
        player.velocity = {};
        player.grounded = false;
        look(settings().at("look"));
        trigger("respawn");
    }
}
void World::guest(const Input& input) {
    for (auto& key : input.buttons)
        if (data.at("bindings").has(key)) trigger(data.at("bindings").str(key));
    moveAvatar(input);
    if (!data.has("plane")) sensors(input.use);
}
J World::snapshot() const {
    J hidden = J::obj(), rigid = J::obj(), clips = J::obj(), cells = J::list();
    for (auto& l : loaded)
        cells.push(l);
    for (auto& [id, e] : entities) {
        if (!e.visible) hidden[id] = true;
        if (!e.clip.empty() || e.anim.size())
            clips[id] = J{{"name", e.clip}, {"frame", e.clipStart}, {"anim", e.anim}};
        if (e.dynamic >= 0) {
            auto& b = physics.bodies[e.dynamic];
            rigid[id] = J{{"at", b.center.json()},
                          {"rot", b.q.angles().json()},
                          {"orientation", b.q.json()},
                          {"linear", b.velocity.json()},
                          {"angular", b.spin.json()}};
        }
    }
    J snapshotData = {{"revision", data.str("revision")},
                      {"frame", frame},
                      {"at", player.feet.json()},
                      {"velocity", player.velocity.json()},
                      {"look", A{pitch, yaw}},
                      {"grounded", player.grounded},
                      {"spawn", spawn.json()},
                      {"won", won},
                      {"objective", objective},
                      {"hidden", hidden},
                      {"bodies", rigid},
                      {"cells", cells},
                      {"loops", loops},
                      {"travel", travel},
                      {"camera", shot},
                      {"inside", inside},
                      {"timers", timers},
                      {"touching", touching},
                      {"state", state},
                      {"fired", fired},
                      {"clips", clips}};
    if (data.has("plane")) snapshotData["plane"] = layer2;
    return snapshotData;
}
J World::status() const {
    int active = 0;
    for (auto& [_, e] : entities)
        active += e.loaded;
    J snap = snapshot();
    auto cam = camera();
    J view = {{"eye", cam.eye.json()},
              {"forward", cam.forward.json()},
              {"fov", cam.fov},
              {"caption", caption()},
              {"sequence", shot.str("sequence")},
              {"time", shot.has("sequence") ? playhead() : 0}};
    return J{{"snapshot", snap},      {"view", view},
             {"events", events},      {"grounded", player.grounded},
             {"active", active},      {"loaded", snap.at("cells")},
             {"paused", paused},      {"hud", hud},
             {"prompt", prompt},      {"physics", physics.stats()},
             {"stream", streamInfo()}};
}
J World::query(const J& op) {
    auto name = op.str("op");
    if (name == "state") return status();
    if (name == "inspect") {
        auto& e = entity(op.str("id"));
        require(e.loaded, "Entity is outside loaded cells");
        return J{{"id", e.id},
                 {"at", e.pos.json()},
                 {"rot", e.rot.angles().json()},
                 {"visible", e.visible},
                 {"clip", e.clip}};
    }
    if (name == "path") return route(vec(op.at("at")), op.str("to"));
    if (name == "contacts") {
        A rows;
        for (auto& c : physics.contacts)
            rows.emplace_back(J{{"a", physics.bodies[c.a].id},
                                {"b", physics.bodies[c.b].id},
                                {"normal", c.n.json()},
                                {"position", c.point.json()},
                                {"depth", c.depth},
                                {"impulse", c.normalImpulse}});
        return rows;
    }
    if (name == "ray" || name == "sweep") {
        auto view = camera();
        auto from = vec(op.at("origin"), view.eye), dir = vec(op.at("direction"), view.forward);
        auto range = op.num("distance", 500);
        auto hit = name == "sweep" ? physics.sweep(from, dir, range, op.num("radius"))
                                   : physics.cast(from, dir, range);
        if (!hit) return J{{"hit", false}};
        return J{{"hit", true},
                 {"id", hit->id},
                 {"distance", hit->distance},
                 {"point", hit->point.json()},
                 {"normal", hit->normal.json()}};
    }
    throw std::runtime_error("Unknown query");
}
} // namespace hn
