// WebAssembly ABI. Large buffers stay in linear memory, JSON carries metadata.
#include "geometry.hpp"
#include <emscripten.h>
namespace hn {
std::unique_ptr<World> world;
std::unique_ptr<Scene> scene;
J original;
int avatar = -1, cloth = 0;
string output, local;
J others;
void World::replicate(const J& packet, const string& id) {
    auto& s = packet.at("world");
    require(s.str("revision") == data.str("revision"), "Network revision mismatch");
    auto& self = packet.at("players").at(id);
    if (self.null()) return;
    frame = s.integer("frame");
    state = s.at("state");
    shot = s.at("camera");
    prompt = self.str("prompt");
    objective = s.str("objective");
    won = s.yes("won");
    message = packet.str("message");
    messageUntil = message.empty() ? 0 : frame + 6;
    player.feet = vec(self.at("at"));
    player.velocity = vec(self.at("velocity"));
    player.grounded = self.yes("grounded");
    for (auto& [key, e] : entities) {
        e.visible = !s.at("hidden").yes(key);
        auto& b = s.at("bodies").at(key);
        if (e.dynamic >= 0 && b.object()) {
            auto& body = physics.bodies.at(e.dynamic);
            body.center = vec(b.at("at"));
            auto& q = b.at("orientation");
            body.q = Q{vec(q), q[3].f()}.unit();
            body.velocity = vec(b.at("linear"));
            body.spin = vec(b.at("angular"));
        }
        auto& t = s.at("travel").at(key);
        if (t.object()) {
            e.pos = vec(t.at("at"));
            e.rot = Q::euler(vec(t.at("rot")));
        }
        if (s.at("clips").has(key)) {
            auto& c = s.at("clips").at(key);
            e.anim = c.at("anim");
            e.clip = c.str("name");
            e.clipStart = c.integer("frame");
        }
        animate(e);
    }
    for (auto& a : packet.at("sounds").items())
        sounds.push_back({a.str("asset"), a.num("db"), a.yes("loop"), {}});
    syncBodies();
    pump();
    stream();
}
template <class T> double address(const T* p) {
    return double(reinterpret_cast<uintptr_t>(p));
}
J start(const J& save) {
    scene.reset();
    world = std::make_unique<World>(original, path("/game"), save);
    scene = std::make_unique<Scene>(*world);
    local = "";
    others = J{};
    avatar = scene->makeMesh(J{{"kind", "ball"}, {"sides", 12}});
    scene->fixed = scene->meshes.size();
    cloth = int(scene->materials.size());
    Material suit;
    suit.base = {.025f, .56f, .66f};
    suit.emission = .38f;
    scene->materials.push_back(suit);
    Material rubber;
    rubber.base = {.014f, .025f, .032f};
    rubber.metal = .3f;
    scene->materials.push_back(rubber);
    Material trim;
    trim.base = {.89f, .69f, .25f};
    trim.metal = .74f;
    scene->materials.push_back(trim);
    J mats = J::list(), embedded = J::obj();
    for (auto& m : scene->materials)
        mats.push(J{{"base", m.base.json()},
                    {"scale", m.scale},
                    {"metal", m.metal},
                    {"rough", m.roughness},
                    {"glow", m.emission},
                    {"style", m.style},
                    {"accent", m.accent},
                    {"opacity", m.opacity},
                    {"albedo", m.albedo},
                    {"normal", m.normal},
                    {"orm", m.orm}});
    for (auto& [key, bytes] : scene->embedded)
        embedded[key] = A{address(bytes.data()), bytes.size()};
    return {{"materials", mats}, {"embedded", embedded}, {"stream", world->streamInfo()}};
}
J collect(float aspect) {
    auto& w = *world;
    auto& s = *scene;
    w.pump();
    s.collect(w, aspect);
    auto cam = w.camera();
    A meshes, draws, lights, sounds;
    Draw shell{avatar, cloth, true, {}}, joints{avatar, cloth + 1, true, {}}, trim{avatar, cloth + 2, true, {}};
    for (auto& [id, user] : others.fields())
        if (id != local) {
            V p = vec(user.at("at")), v = vec(user.at("velocity"));
            auto q = Q::euler({0, user.at("look")[1].f(), 0});
            auto piece = [&](Draw& d, V pos, V size, float angle = 0) {
                d.transforms.push_back(M::pose(p + q * pos, q * Q::axis(right, angle), size));
            };
            piece(shell, {0, 1.56f, 0}, {.375f, .397f, .369f});
            piece(joints, {0, 1.58f, -.074f}, {.346f, .222f, .314f});
            piece(trim, {0, 1.365f, 0}, {.31f, .074f, .29f});
            piece(joints, {0, 1.0f, 0}, {.417f, .54f, .3f});
            piece(shell, {0, 1.179f, 0}, {.503f, .47f, .329f});
            piece(joints, {0, 1.14f, .158f}, {.33f, .465f, .19f});
            piece(trim, {0, 1.21f, .252f}, {.21f, .051f, .03f});
            for (float sign : {-1.f, 1.f}) {
                float k = sign * sinf(w.frame * .208f) * sat(sqrtf(v.x * v.x + v.z * v.z) * .29f);
                float lift = .065f * std::max(k, 0.f);
                piece(shell, {sign * .124f, .666f, .058f * k}, {.192f, .42f, .205f}, -.39f * k);
                piece(joints, {sign * .124f, .441f, .126f * k}, {.182f, .186f, .181f});
                piece(shell, {sign * .124f, .275f + lift, .177f * k}, {.153f, .36f, .157f}, -.32f * k);
                piece(joints, {sign * .124f, .089f + lift, .234f * k - .055f}, {.182f, .158f, .289f});
                piece(shell, {sign * .262f, 1.214f, 0}, {.181f, .259f, .213f});
                piece(joints, {sign * .292f, 1.019f, -.07f * k}, {.125f, .336f, .131f}, .44f * k);
                piece(trim, {sign * .309f, .924f, -.106f * k - .041f}, {.14f, .085f, .15f});
                piece(shell, {sign * .31f, .848f, -.144f * k - .085f}, {.159f, .233f, .17f}, .41f + .37f * k);
                piece(joints, {sign * .31f, .708f, -.183f * k - .14f}, {.119f, .169f, .135f});
            }
        }
    for (auto d : {&shell, &joints, &trim})
        if (!d->transforms.empty()) s.draws.push_back(std::move(*d));
    static_assert(sizeof(M) == 48 && sizeof(Vertex) == 32);
    for (int i = 0; i < int(s.meshes.size()); i++) {
        auto& m = s.meshes[i];
        bool skin = s.deformed.contains(i);
        auto& vertices = skin ? s.deformed.at(i) : m.vertices;
        meshes.push_back(A{m.version, address(vertices.data()), vertices.size(), address(m.indices.data()),
                           m.indices.size(), skin});
    }
    for (auto& d : s.draws)
        draws.push_back(A{d.mesh, d.material, address(d.transforms.data()), d.transforms.size(), d.shadow});
    for (auto& l : s.lights) {
        lights.push_back(A{l.pos.json(), l.tint.json(), l.range, l.dir.json(), l.cosAngle});
        if (lights.size() == 8) break;
    }
    for (auto& a : w.sounds)
        sounds.push_back(A{a.asset, a.db, a.loop});
    w.sounds.clear();
    return {{"frame", w.frame},
            {"forward", cam.forward.json()},
            {"right", cam.horizontal.json()},
            {"up", cam.vertical.json()},
            {"eye", cam.eye.json()},
            {"fov", cam.fov},
            {"far", cam.farPlane},
            {"draw", draws},
            {"meshes", meshes},
            {"lights", lights},
            {"sounds", sounds},
            {"prompt", w.prompt},
            {"message", w.frame < w.messageUntil ? w.message : ""},
            {"won", w.won},
            {"objective", w.objective},
            {"hud", w.hud},
            {"state", w.state},
            {"stream", w.streamInfo()}};
}
J execute(const J& op) {
    auto name = op.str("op");
    if (name == "init") {
        original = readJson("/game/game.json");
        return start({});
    }
    require(world != nullptr, "Not initialized");
    auto& w = *world;
    if (name == "reset") return start({});
    if (name == "restore") return start(op.at("snapshot"));
    if (name == "replica") {
        local = op.str("id");
        others = op.at("packet").at("players");
        w.replicate(op.at("packet"), local);
        return true;
    }
    if (name == "draw") return collect(op.num("aspect", 1.6f));
    if (name == "stream") {
        w.pump();
        return w.streamInfo();
    }
    if (name == "page") {
        w.install(op.str("key"), op.at("page"));
        return true;
    }
    if (name == "step") {
        auto& m = op.at("move");
        Input input{m[0].f(), m[1].f(), op.yes("sprint"), op.yes("jump"), op.yes("use")};
        for (auto& k : op.at("buttons").items())
            input.buttons.push_back(k.text());
        w.look(op.at("look"));
        int n = std::clamp(op.integer("frames", 1), 0, 216000);
        for (int i = 0; i < n && !w.paused && local.empty(); i++) {
            w.tick(input);
            input.buttons.clear();
        }
        return w.frame;
    }
    if (name == "pose") return scene->skeleton(w, op.str("id"));
    if (name == "geometry") {
        scene->collect(w, 1.6f);
        return scene->virtualStats;
    }
    if (name == "audit") return scene->audit(w);
    if (name == "state" || name == "ray" || name == "inspect" || name == "contacts" || name == "path")
        return w.query(op);
    w.action(op);
    return true;
}
extern "C" EMSCRIPTEN_KEEPALIVE const char* hn(const char* json) {
    try {
        output = execute(J::parse(json)).dump();
    } catch (const std::exception& e) {
        output = J{{"error", e.what()}}.dump();
    }
    return output.c_str();
}
} // namespace hn
