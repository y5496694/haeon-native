#include "geometry.hpp"
namespace hn {
void World::replicate(const J& packet, const string& id) {
    auto& s = packet.at("world");
    require(s.str("revision") == data.str("revision"), "Network revision mismatch");
    auto& self = packet.at("players").at(id);
    require(self.object(), "Missing local player");
    if (local.empty()) look(self.at("look"));
    local = id;
    remote = packet.at("players");
    frame = s.integer("frame");
    state = s.at("state");
    shot = s.at("camera");
    if (data.has("plane")) layer2 = s.at("plane");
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
    sequenceStep(false);
    if (data.has("circuit")) poseCar();
    galleryStep({}, false);
    pump();
    stream();
}
void Scene::prepareAvatars() {
    if (avatar >= 0) return;
    avatar = makeMesh(J{{"kind", "ball"}, {"sides", 12}});
    fixed = meshes.size();
    cloth = int(materials.size());
    Material suit;
    suit.base = {.025f, .56f, .66f};
    suit.emission = .38f;
    materials.push_back(suit);
    Material rubber;
    rubber.base = {.014f, .025f, .032f};
    rubber.metal = .3f;
    materials.push_back(rubber);
    Material trim;
    trim.base = {.89f, .69f, .25f};
    trim.metal = .74f;
    materials.push_back(trim);
}
void Scene::drawPeers(const World& w) {
    if (w.local.empty()) return;
    prepareAvatars();
    Draw shell{avatar, cloth, true, {}}, joints{avatar, cloth + 1, true, {}}, trim{avatar, cloth + 2, true, {}};
    for (auto& [id, user] : w.remote.fields())
        if (id != w.local) {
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
        if (!d->transforms.empty()) draws.push_back(std::move(*d));
}
} // namespace hn
