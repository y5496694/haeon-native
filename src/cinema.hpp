#pragma once
// Included once by world.cpp. Curves use the same 60 Hz clock as simulation.
namespace hn {
namespace cinema {
struct Segment {
    const J &a, &b, &before, &after;
    float u;
    V point(const string& key) const {
        V p = vec(a.at(key)), q = vec(b.at(key));
        if (a.str("curve") != "spline") return mix(p, q, u);
        V p0 = vec(before.at(key)), q1 = vec(after.at(key));
        float t2 = u * u, t3 = t2 * u;
        return p * (2 * t3 - 3 * t2 + 1) + q * (3 * t2 - 2 * t3) + (q - p0) * (.5f * (t3 - 2 * t2 + u)) +
               (q1 - p) * (.5f * (t3 - t2));
    }
    Q rotation() const { return slerp(Q::euler(vec(a.at("rot"))), Q::euler(vec(b.at("rot"))), u); }
};
static Segment sample(const J& keys, int t) {
    size_t last = keys.size() - 1, i = 0;
    while (i < last && t >= keys[i + 1].integer("time"))
        ++i;
    size_t j = std::min(i + 1, last);
    float u = sat(float(t - keys[i].integer("time")) /
                  std::max(1, keys[j].integer("time") - keys[i].integer("time")));
    auto curve = keys[i].str("curve");
    if (curve == "cut") u = 0;
    if (curve == "smooth") u = smooth(u);
    return {keys[i], keys[j], keys[i ? i - 1 : 0], keys[std::min(j + 1, last)], u};
}
} // namespace cinema

const J& World::sequence() const {
    return data.at("sequences").at(shot.str("sequence"));
}
int World::playhead() const {
    return std::max(0, frame - shot.integer("start"));
}
string World::caption() const {
    if (shot.has("sequence")) {
        int t = playhead();
        for (auto& line : sequence().at("subtitles").items())
            if (line.integer("time") <= t && t < line.integer("until")) return line.str("text");
    }
    return frame < messageUntil ? message : "";
}
void World::stopSequence() {
    for (auto& [id, transform] : shot.at("origins").fields()) {
        auto& e = entity(id);
        e.pos = vec(transform.at("at"));
        e.rot = Q::euler(vec(transform.at("rot")));
    }
    shot = J::obj();
}
void World::sequenceStep(bool cues, int depth) {
    if (!shot.has("sequence")) return;
    auto& seq = sequence();
    require(seq.object(), "Unknown sequence");
    int t = playhead();
    if (t > seq.integer("length") && !seq.yes("hold")) {
        auto end = seq.str("end");
        stopSequence();
        if (cues && !end.empty()) trigger(end, "", depth + 1);
        return;
    }
    for (auto& [id, keys] : seq.at("actors").fields()) {
        auto& e = entity(id);
        auto span = cinema::sample(keys, t);
        e.pos = span.point("at");
        e.rot = span.rotation();
    }
    if (!cues) return;
    auto original = shot.str("sequence");
    for (auto& cue : seq.at("events").items())
        if (cue.integer("time") == t) {
            trigger(cue.str("event"), "", depth + 1);
            if (original != shot.str("sequence")) break;
        }
}
void World::playSequence(const J& op, int depth) {
    auto name = op.str("name");
    if (name.empty()) {
        stopSequence();
        return;
    }
    auto& seq = data.at("sequences").at(name);
    int time = op.integer("time");
    require(seq.object() && time >= 0 && time <= seq.integer("length"), "Invalid sequence or time");
    stopSequence();
    shot = J{{"sequence", name}, {"start", frame - time}};
    for (auto& [id, _] : seq.at("actors").fields()) {
        auto& e = entity(id);
        shot["origins"][id] = J{{"at", e.pos.json()}, {"rot", e.rot.angles().json()}};
    }
    sequenceStep(!op.yes("silent"), depth);
}
void World::cinemaCamera(Camera& cam) const {
    auto& seq = sequence();
    auto span = cinema::sample(seq.at("keys"), playhead());
    cam.eye = span.point("at");
    V target = span.point("focus");
    auto it = entities.find(seq.str("track"));
    if (it != entities.end()) target += it->second.pos;
    V f = (target - cam.eye).unit();
    if (f.sq() < .9f) f = front;
    cam.forward = f;
    cam.fov = span.a.num("fov") * (1 - span.u) + span.b.num("fov") * span.u;
    float roll = span.a.num("roll") * (1 - span.u) + span.b.num("roll") * span.u;
    cam.horizontal = Q::axis(f, roll * rad) * cross(f, fabsf(f.y) > .999f ? right : up).unit();
    cam.vertical = cross(cam.horizontal, f);
}
} // namespace hn
