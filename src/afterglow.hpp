#pragma once
#include "world.hpp"
namespace hn::afterglow {
constexpr float step = 1.f / 60, span = 84;
inline float lane(float v) {
    return fabsf(std::remainder(v, span));
}
inline float curb(V p) {
    return std::min(lane(p.x), lane(p.z));
}
inline bool blocked(V p, float radius = 0) {
    return std::max(fabsf(p.x), fabsf(p.z)) > 256 - radius || curb(p) > 11.46f - radius;
}
inline float angle(V d) {
    return atan2f(-d.x, -d.z) * deg;
}
inline float approach(float a, float b, float f) {
    return std::remainder(a + std::remainder(b - a, 360.f) * f, 360.f);
}
inline Q heading(float a) {
    return Q::axis(up, a * rad);
}
inline float dist(V d) {
    return sqrtf(d.x * d.x + d.z * d.z);
}
inline V project(V p) {
    if (lane(p.x) < lane(p.z))
        p.x = roundf(p.x / span) * span;
    else
        p.z = roundf(p.z / span) * span;
    p.y = 0;
    return p;
}
inline vector<V> pathTo(V p, V g) {
    // Find the shortest route via road centre lines. Skip intermediate corners on one street.
    V a = project(p), b = project(g);
    bool v = lane(p.x) < lane(p.z), t = lane(g.x) < lane(g.z);
    vector<V> path{p};
    if (v != t)
        path.push_back(v ? V{a.x, 0, b.z} : V{b.x, 0, a.z});
    else if (v && a.x != b.x) {
        float z = roundf(a.z / span) * span;
        path.push_back({a.x, 0, z});
        path.push_back({b.x, 0, z});
    } else if (!v && a.z != b.z) {
        float x = roundf(a.x / span) * span;
        path.push_back({x, 0, a.z});
        path.push_back({x, 0, b.z});
    }
    path.push_back(g);
    return path;
}
inline Camera camera(const World& w) {
    auto& s = w.state;
    bool riding = s.yes("motorOn");
    int mode = s.integer("view");
    float v = sat(fabsf(s.num("velocity")) / 35);
    float pitch = std::clamp(w.pitch, -57.f, 17.f);
    Q q = Q::euler({pitch, w.yaw, 0});
    Camera cam;
    cam.forward = q * front;
    cam.vertical = q * up;
    cam.horizontal = q * right;
    cam.fov = riding ? 56 + v * 10 : 49;
    cam.farPlane = 320;
    V origin = w.player.feet + up * (riding ? 1.18f : 1.32f);
    float distance = riding ? (mode == 1 ? 9.1f : 6.31f) + v * .95f : (mode == 1 ? 5.15f : 3.42f);
    if (!riding) origin += cam.horizontal * .56f;
    if (riding && mode == 2) {
        auto car = heading(s.num("bearing"));
        origin += car * front * .74f;
        origin.y = 1.375f;
        distance = 0;
        cam.fov = 68 + 10 * v;
    }
    float shake = std::max(0.f, (s.num("jolt") - w.frame) / 20.f);
    origin += cam.vertical * (.067f * shake * sinf(w.frame * 2.4f) + .004f * v * sinf(w.frame * .8f));
    cam.eye = origin;
    for (float d = 0; d < distance;) {
        d = std::min(d + .135f, distance);
        auto pos = origin - cam.forward * d;
        if (curb(pos) > 11.36f) break;
        cam.eye = pos;
    }
    cam.eye.y = std::max(.38f, cam.eye.y);
    return cam;
}
inline void update(World& w, const Input& input, bool tick) {
    auto& s = w.state;
    auto& feet = w.player.feet;
    int f = w.frame;
    auto key = [&](const char* name) {
        return std::find(input.buttons.begin(), input.buttons.end(), string(name)) != input.buttons.end();
    };
    auto note = [&](string text, int n = 125) {
        w.message = text;
        w.messageUntil = f + n;
    };
    auto sound = [&](const string& asset, float db = -9.f) { w.sounds.push_back({asset, db, false, {}}); };
    if (!tick && w.loops.size() == 0) {
        for (auto [name, db] : std::map<string, int>{
                 {"motor", -10}, {"air", -13}, {"skid", -14}, {"siren", -15}, {"rain", -21}, {"radio", -15}}) {
            w.loops[name] = db;
            w.sounds.push_back({name, float(db), true, {}});
        }
    }
    if (key("C")) s["view"] = (s.integer("view") + 1) % (s.yes("motorOn") ? 3 : 2);
    if (key("M")) s["map"] = !s.yes("map");
    if (key("T")) {
        s["radioOff"] = !s.yes("radioOff");
        note(s.yes("radioOff") ? "라디오 꺼짐" : "91.4 FM   /   아침이 오기 전에");
    }
    int stage = s.integer("stage");
    int transition = s.integer("enter");
    bool ride = s.yes("motorOn");
    bool chase = stage == 2 || stage == 3;
    V car = vec(s.at("car"), {5.95f, 0, 29.8f});
    float a = s.num("bearing"), v = s.num("velocity"), steer = s.num("steer"), slide = s.num("slide");
    float facing = s.num("facing");
    if (!s.has("stage")) s["stage"] = stage;
    auto& hero = w.entity("hero");
    V pickup{9.9f, .1f, -127}, gate1{128, 0, -84}, gate2{168, 0, 51}, safe{-105, .1f, 93.9f};
    V dest = stage == 1 ? pickup : stage == 2 ? gate1 : stage == 3 ? gate2 : safe;
    auto wheels = [&](int index, V p, float yaw, float turn, float roll, bool visible) {
        string id = "car" + std::to_string(index);
        Q q = heading(yaw);
        auto& e = w.entity(id);
        e.pos = p;
        e.visible = visible;
        e.rot = q;
        if (!index) e.rot = q * Q::euler({-.59f * input.forward, 0, steer * 1.73f * sat(fabsf(v) / 15)});
        int k = 0;
        for (int b : {-1, 1}) {
            for (int z : {-1, 1}) {
                auto& wheel = w.entity(id + "w" + std::to_string(k++));
                wheel.visible = visible;
                wheel.pos = p + q * V{b * .872f, .36f, z * 1.44f};
                wheel.rot =
                    q * heading(z < 0 ? -turn * 26 : 0) * Q::axis(right, -roll) * heading(b < 0 ? 180.f : 0.f);
            }
            if (index == 0 || index == 24) {
                auto& h = w.entity(id + "head" + std::to_string(b));
                h.visible = visible;
                h.pos = p + q * V{b * .71f, .65f, -2.32f};
                h.rot = q * Q::euler({-9, 0, 0});
                auto& t = w.entity(id + "tail" + std::to_string(b));
                t.visible = visible;
                t.pos = p + q * V{b * .76f, .65f, 2.47f};
            }
        }
    };
    auto begin = [&](const string& clip, int fade = 8) {
        if (hero.clip == clip) return;
        hero.anim =
            J{{"from", J{{"name", hero.clip}, {"frame", hero.clipStart}, {"rate", hero.anim.num("rate", 1)}}},
              {"fade", fade},
              {"loop", clip != "Reach" && clip != "Jump"},
              {"rate", clip == "Run"     ? 1.43f
                       : clip == "Walk"  ? 1.35f
                       : clip == "Sneak" ? 1.34f
                       : clip == "Reach" ? 1.47f
                                         : 1.f}};
        hero.clipStart = f;
        hero.clip = clip;
    };
    auto advance = [&](int n, string text) {
        stage = n;
        s["stage"] = stage;
        note(text, 165);
        sound(stage == 5 ? "end" : "chime");
    };
    if (key("H") && stage == 5) {
        advance(ride ? 1 : 0, "새 의뢰가 도착했습니다");
        s["elapsed"] = 0;
        s["hits"] = 0;
    }
    if (key("Q")) {
        car = project(feet);
        a = lane(feet.x) < lane(feet.z) ? 0.f : -90.f;
        v = slide = steer = 0;
        if (ride)
            feet = car;
        else {
            car += heading(a) * front * 3.f;
            if (blocked(car, 1)) car -= heading(a) * front * 6.f;
        }
        note("차량을 도로에 복귀시켰습니다");
    }
    if (tick && stage > 0 && stage < 5) s["elapsed"] = s.integer("elapsed") + 1;
    bool use = tick && (input.use || key("F"));
    if (use && ride) {
        if (fabsf(v) > 3)
            note("속도를 줄인 뒤 하차하세요");
        else {
            V door = car - heading(a) * right * 1.69f;
            if (blocked(door, .45f)) door = car + heading(a) * right * 1.69f;
            feet = door;
            ride = false;
            v = slide = 0;
            s["view"] = 0;
            facing = a;
            w.pitch = -10;
            use = false;
            sound("clutch");
        }
    }
    if (!ride && !transition && use) {
        if ((stage == 1 || stage == 4) && dist(dest - feet) < 3.65f) {
            if (stage == 1) {
                advance(2, "증거 확보   /   순찰차가 출동했습니다");
                s["patrol"] = V{1, 0, -181}.json();
                s["copAngle"] = 180;
            } else {
                advance(5, "의뢰 완료   /   제보 영상 인계");
                s["payout"] = std::max(120000, 540000 - s.integer("elapsed") * 24 - s.integer("hits") * 9000);
            }
        } else if (dist(car - feet) < 4.4f && feet.y < .23f) {
            transition = 34;
            begin("Reach");
            s["entryPoint"] = feet.json();
            sound("clutch");
        }
    }
    if (!ride && transition) {
        V door = car + heading(a) * right * (dot(feet - car, heading(a) * right) < 0 ? -1.37f : 1.37f);
        if (tick) --transition;
        feet = mix(vec(s.at("entryPoint")), door, smooth(1 - transition / 34.f));
        facing = angle(car - feet);
        if (!transition) {
            ride = true;
            w.yaw = a;
            w.pitch = -10;
            s["view"] = 0;
            if (stage == 0) advance(1, "소하동   /   제보자의 보관함을 찾으세요");
            sound("clutch");
        }
    }
    auto bump = [&]() {
        if (f > s.integer("lastHit") + 25 && fabsf(v) > 3) {
            s["lastHit"] = f;
            s["hits"] = s.integer("hits") + 1;
            s["jolt"] = f + 19;
            sound("thud", -5);
        }
        v *= -.205f;
        slide = 0;
    };
    if (!tick && ride) feet = car;
    if (ride && tick) {
        if (fabsf(w.yaw - s.num("lastYaw", w.yaw)) > .04f) s["freeLook"] = f + 48;
        if (f > s.integer("freeLook") && fabsf(v) > 1.2f) w.yaw = approach(w.yaw, a, .087f);
        float gas = input.forward;
        float wind = .38f + .0094f * v * v;
        float accel = gas * v < 0 ? 17.1f : (gas > 0 ? 10.87f : 6.6f);
        if (input.jump) wind += 13;
        if (!gas) wind += 1.42f;
        v += gas * accel * step;
        v = std::copysign(std::max(0.f, fabsf(v) - wind * step), v);
        v = std::clamp(v, -10.f, 35.f);
        steer += (input.side - steer) * (input.side == 0 ? .205f : .129f);
        float turn = steer * (input.jump ? 1.52f : 1.f) * std::clamp(v * .173f, -1.f, 1.f) *
                     std::clamp(1.95f - fabsf(v) * .032f, .83f, 1.76f);
        a = std::remainder(a - turn, 360.f);
        slide += (steer * v * (input.jump ? -.42f : -.065f) - slide) * (input.jump ? .055f : .11f);
        V delta = heading(a) * V{slide, 0, -v} * step;
        V next = car + delta;
        bool hit = false;
        for (float z : {-1.4f, 0.f, 1.4f}) {
            V p = next + heading(a) * front * z;
            if (blocked(p, 1.01f) || curb(p) > 7.46f) hit = true;
        }
        if (hit) {
            a = std::remainder(a + turn, 360.f);
            bump();
        } else
            car = next;
        feet = car;
        s["lastYaw"] = w.yaw;
        s["scrub"] = sat(fabsf(slide) * .16f + (input.jump ? .9f : 0) * sat(fabsf(v) * .2f));
        s["spin"] = std::remainder(s.num("spin") + v * step / .36f, tau);
    } else if (!ride && !transition && tick) {
        V wish = heading(w.yaw) * V{input.side, 0, -input.forward}.unit();
        bool moving = wish.sq() > .1f, slow = input.jump ? false : chase && !input.sprint;
        float speed = input.sprint ? 5.27f : slow ? .89f : 1.84f;
        V move = wish * (speed * step);
        if (moving) facing = approach(facing, angle(wish), .195f);
        for (int i : {0, 2}) {
            auto p = feet;
            p[i] += move[i];
            V local = heading(-a) * (p - car);
            if (!blocked(p, .34f) && (fabsf(local.x) > 1.24f || fabsf(local.z) > 2.56f)) feet = p;
        }
        if (input.jump && f >= s.integer("land")) s["land"] = f + 62;
        int left = s.integer("land") - f;
        float t = sat((left - 10.f) / 44.f);
        feet.y = (curb(feet) > 8.1f ? .107f : 0) + 3.38f * t * (1 - t);
        begin(left > 0 ? "Jump" : !moving ? "Idle" : input.sprint ? "Run" : slow ? "Sneak" : "Walk");
        if (moving && left <= 0 && f >= s.integer("footfall")) {
            sound("step", -17);
            s["footfall"] = f + (input.sprint ? 15 : slow ? 38 : 25);
        }
    }
    hero.pos = feet;
    hero.rot = heading(facing + 180);
    hero.visible = !ride;
    w.player.grounded = feet.y < .16f;
    for (int i = 1; i < 24; i++) {
        string id = "traffic" + std::to_string(i);
        int line = (i - 1) % 7 - 3;
        bool horizontal = i >= 12;
        float sign = (i % 2) ? 1.f : -1.f;
        float speed = 7.1f + (i % 5) * 1.43f;
        float l = s.num(id, std::remainder(i * 91.1f + 51.f, 500.f));
        float x = line * 84.f + sign * 2.18f;
        V p = horizontal ? V{l, 0, x} : V{x, 0, l};
        float yaw = horizontal ? -90 * sign : sign > 0 ? 0.f : 180.f;
        auto d = heading(yaw) * front;
        auto rel = car - p;
        bool wait = dot(rel, d) > 0 && dot(rel, d) < 9 && fabsf(dot(rel, heading(yaw) * right)) < 2.1f;
        if (!wait && tick) s[id] = std::remainder(l + speed * step * (horizontal ? d.x : d.z), 504.f);
        wheels(i, p, yaw, 0, l / .36f * sign * (horizontal ? 1 : -1), dist(p - feet) < 118);
        if (ride && tick && dist(p - car) < 3.01f && fabsf(v) > 2) {
            bump();
            car += (car - p).unit() * .38f;
            feet = car;
        }
    }
    for (int i = 0; i < 22; i++) {
        auto& e = w.entity("ped" + std::to_string(i));
        float z = std::remainder(i * 66.31f + 25.f + f * (i % 2 ? .022f : -.022f), 504.f);
        int street = (i % 5) - 2;
        float x = 84.f * street + (i % 3 ? 9.38f : -9.38f);
        bool across = i > 11;
        e.pos = across ? V{z, .1f, x} : V{x, .1f, z};
        if (curb(e.pos) < 8.06f) e.pos.y = 0;
        e.rot = heading((across ? 90.f : 0.f) + (i % 2 ? 0 : 180.f));
        e.clipStart = -i * 21;
        // Approach the curb when the vehicle passes close.
        float proximity = sat(1 - dist(e.pos - car) / 4);
        float& lateral = across ? e.pos.z : e.pos.x;
        lateral += proximity * std::copysign(1.02f, std::remainder(lateral, 84.f));
        e.visible = dist(e.pos - feet) < 55;
    }
    // The patrol follows the same street network. A full pressure meter forfeits the evidence.
    chase = stage == 2 || stage == 3;
    V cop = vec(s.at("patrol"), {0, 0, -181});
    float ca = s.num("copAngle", 180);
    if (chase && tick) {
        V goal = pathTo(cop, feet)[1];
        if (dist(goal - cop) < 4.5f) goal = feet;
        float gap = dist(feet - cop);
        ca = approach(ca, angle(goal - cop), .12f);
        float velocity = gap < 4 ? 0.f : std::min(20.f, 5.f + gap * .36f);
        auto proposed = cop + heading(ca) * front * (velocity * step);
        if (!blocked(proposed, 1.2f))
            cop = proposed;
        else
            cop = mix(cop, project(cop), .09f);
        s["patrol"] = cop.json();
        s["copAngle"] = ca;
        float risk = sat(s.num("risk") + (gap < 8 ? 1.f / 530 : -1.f / 820));
        s["risk"] = risk;
        if (risk >= 1) {
            s["risk"] = 0;
            advance(1, "증거 압수   /   보관함에서 다시 확보하세요");
            chase = false;
        } else if (ride && dist(dest - car) < 12.8f) {
            if (stage == 2)
                advance(3, "첫 번째 중계기 통과   /   남쪽으로 이동");
            else {
                advance(4, "추적 신호 차단   /   은신처에서 영상을 넘기세요");
                chase = false;
                s["risk"] = 0;
            }
        }
    }
    wheels(0, car, a, steer, s.num("spin"), true);
    wheels(24, cop, ca, 0, f * .41f, chase);
    for (int side : {-1, 1}) {
        auto& light = w.entity("beacon" + std::to_string(side));
        light.visible = chase;
        light.pos = cop + heading(ca) * V{.272f * side, 1.423f, .15f};
        light.rot = heading(ca);
        auto& flash = w.entity("flash" + std::to_string(side));
        flash.visible = chase && ((f / 7) % 2 == (side > 0));
        flash.pos = light.pos + up * .22f;
    }
    V box = stage == 4 ? safe : pickup;
    for (auto id : {"caseBox", "caseLine", "caseLight"}) {
        auto& e = w.entity(id);
        e.visible = stage == 1 || stage == 4;
        e.pos = box + up * (id == string("caseLight") ? .97f : id == string("caseLine") ? .445f : .27f);
    }
    s["bearing"] = a;
    s["velocity"] = v;
    s["steer"] = steer;
    s["slide"] = slide;
    s["enter"] = transition;
    s["car"] = car.json();
    s["facing"] = facing;
    s["motorOn"] = ride;
    s["alert"] = chase;
    s["gear"] = 1 + int(fabsf(v) / 8);
    s["rpm"] = 990 + fabsf(v) * 131 + fmodf(fabsf(v), 8) * 267;
    s["load"] = fabsf(input.forward);
    s["speed"] = fabsf(v) * 3.6f;
    dest = stage == 1 ? pickup : stage == 2 ? gate1 : stage == 3 ? gate2 : stage == 4 ? safe : car;
    s["goal"] = dest.json();
    const char* goals[] = {"엠버 GT에 탑승",   "소하동 보관함에서 영상 회수", "동부 중계기 통과",
                           "남부 중계기 통과", "은신처에 영상 전달",          "자유 주행"};
    w.objective = goals[stage];
    w.prompt = "";
    if (transition)
        w.prompt = "탑승 중";
    else if ((stage == 1 || stage == 4) && dist(dest - feet) < 3.65f)
        w.prompt = ride ? "E    하차" : "E    " + string(stage == 1 ? "영상 회수" : "영상 전달");
    else if (!ride && dist(feet - car) < 4.4f)
        w.prompt = "E    엠버 GT 탑승";
    else if (ride && fabsf(v) < 3)
        w.prompt = "E    하차";
}
} // namespace hn::afterglow
