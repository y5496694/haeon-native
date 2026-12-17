#pragma once
// A closed polyline in metres, parameterized by accumulated horizontal length.
// Heading is positive clockwise as seen on a north-up course map.
namespace hn {
namespace motorsport {
inline V flat(V v) {
    v.y = 0;
    return v;
}
inline float angle(V v) {
    return atan2f(v.x, -v.z);
}
inline float wrap(float a) {
    return std::remainder(a, tau);
}
inline V direction(float a) {
    return {sinf(a), 0, -cosf(a)};
}
inline string clock(int ticks) {
    int ms = std::max(0, ticks) * 1000 / 60;
    auto s = std::to_string(ms / 1000 % 60 + 100).substr(1);
    return std::to_string(ms / 60000) + ":" + s + "." + std::to_string(ms % 1000 + 1000).substr(1);
}
} // namespace motorsport
V World::Track::point(float m) const {
    m = fmodf(m, length);
    if (m < 0) m += length;
    size_t i = std::min(path.size() - 1, size_t(std::upper_bound(arc.begin(), arc.end(), m) - arc.begin() - 1));
    return mix(path[i], path[(i + 1) % path.size()], (m - arc[i]) / (arc[i + 1] - arc[i]));
}
float World::Track::bend(float m) const {
    V a = motorsport::flat(point(m) - point(m - 12)).unit(),
      b = motorsport::flat(point(m + 12) - point(m)).unit();
    return -cross(a, b).y / 12;
}
void World::startRace() {
    for (auto& a : data.at("circuit").at("path").items())
        course.path.push_back(vec(a));
    course.arc.push_back(0);
    for (size_t i = 0; i < course.path.size(); ++i) {
        course.length += motorsport::flat(course.path[(i + 1) % course.path.size()] - course.path[i]).len();
        course.arc.push_back(course.length);
    }
    if (!state.has("lap")) {
        player.feet = course.point(0);
        state["lap"] = 1;
        state["sector"] = 0;
        state["phase"] = "ready";
        state["rpm"] = 960;
        state["gear"] = 1;
        state["heading"] = state["camHeading"] = motorsport::angle(course.point(3) - course.point(-3));
        state["length"] = course.length;
        state["progress"] = 0;
        state["speed"] = 0;
        state["elapsed"] = 0;
        state["best"] = 0;
        state["current"] = 0;
        state["auto"] = false;
        state["demo"] = false;
        state["hits"] = 0;
        state["nitro"] = 0;
        state["charge"] = 0;
        state["boost"] = 0;
        state["drifting"] = false;
        state["camera"] = 0;
    }
    poseCar();
}
void World::poseCar() {
    using namespace motorsport;
    auto& c = data.at("circuit");
    float head = state.num("heading"), m = state.num("progress");
    V f = direction(head);
    V road = course.point(m + 2) - course.point(m - 2);
    float grade = atan2f(road.y, flat(road).len()) * dot(flat(road).unit(), f);
    Q slope = Q::axis(up, -head) * Q::axis(right, grade);
    auto& chassis = entity(c.str("chassis"));
    auto& lights = entity(c.str("lamps"));
    auto& contact = entity(c.str("contact"));
    bool hood = state.integer("camera") == 2 && state.str("phase") == "running";
    chassis.visible = !hood;
    chassis.pos = player.feet + up * state.num("bounce");
    chassis.rot = slope * Q::euler({state.num("dive"), 0, state.num("roll")});
    lights.pos = chassis.pos;
    lights.rot = chassis.rot;
    lights.visible = state.yes("braking") && !hood;
    contact.pos = player.feet + up * .019f;
    contact.rot = slope;
    if (c.has("cockpit")) {
        auto& parts = c.at("cockpit");
        for (int i = 0; i < 4; i++) {
            auto& e = entity(parts[i].text());
            e.visible = hood;
            V offset = i == 0   ? V{}
                       : i == 1 ? V{-.283f, .799f, -.288f}
                                : V{-.283f + (i == 2 ? -.08f : .08f), .879f, -.376f};
            float dial = i == 2 ? state.num("rpm") / 8500.f : state.num("speed") / 280.f;
            float angle = i == 0 ? 0.f : i == 1 ? -state.num("steer") * 1.86f : 2.356f - 4.712f * sat(dial);
            e.pos = chassis.pos + chassis.rot * offset;
            e.rot = chassis.rot * Q::axis({0, 0, 1}, angle);
        }
    }
    if (c.has("ghost")) {
        auto& e = entity(c.str("ghost"));
        float time = std::max(0, frame - state.integer("start")) / 6.f;
        size_t i = size_t(time);
        e.visible = false;
        if (i + 1 < rival.size() && state.str("phase") == "running") {
            auto& a = rival[i];
            auto& b = rival[i + 1];
            float t = time - i;
            V p = mix(vec(a), vec(b), t);
            float yaw = a[3].f() + wrap(b[3].f() - a[3].f()) * t;
            e.pos = p + up * .024f;
            float pitch = atan2f(b[1].f() - a[1].f(), std::max(.1f, flat(vec(b) - vec(a)).len()));
            e.rot = Q::axis(up, -yaw) * Q::axis(right, pitch);
            e.visible = (e.pos - player.feet).sq() > 2.0f;
            state["gap"] = state.num("distance") - std::lerp(a[4].f(), b[4].f(), t);
        }
    }
    auto& wheels = c.at("wheels");
    for (int i = 0; i < 4; i++) {
        auto& e = entity(wheels[i].text());
        int sign = i % 2 == 0 ? -1 : 1;
        e.visible = !hood;
        e.pos = player.feet + slope * V{sign * c.num("track") * .5f, c.num("radius"),
                                        (i < 2 ? -.5f : .5f) * c.num("wheelbase")};
        e.rot = slope * Q::axis(up, i < 2 ? -state.num("wheel") : 0) * Q::axis(right, -state.num("spin")) *
                Q::axis(up, sign < 0 ? pi : 0);
    }
    objective = std::to_string(state.integer("speed")) + " KM/H    " + std::to_string(state.integer("lap")) +
                "/" + std::to_string(c.integer("laps")) + "    " + motorsport::clock(state.integer("current"));
}
void World::raceCamera(Camera& cam) const {
    using namespace motorsport;
    auto phase = state.str("phase");
    float h = state.num("camHeading"), s = state.num("speed") / 244.f, m = state.num("progress");
    V f = direction(h), side = cross(f, up), p = player.feet;
    float grade = (course.point(m + 8).y - course.point(m - 4).y) / 12;
    int mode = state.integer("camera");
    float shake = state.num("shake");
    cam.eye = p - f * (6.2f + s * .88f) + up * (2.22f + s * .23f - 5.f * grade + shake * sinf(frame * 2.3f));
    V focus = p + f * 10.f + up * (-.33f + grade * 8.f);
    cam.fov = 52 + s * 13;
    if (mode == 1) {
        cam.eye = p - f * 4.82f + up * (1.28f - grade * 4 + shake * sinf(frame * 1.71f));
        focus = p + f * 10.f + up * (.01f + grade * 9.f);
        cam.fov = 55 + s * 11;
    } else if (mode == 2) {
        f = direction(state.num("heading"));
        if (data.at("circuit").has("cockpit")) {
            auto& car = entities.at(data.at("circuit").str("chassis"));
            cam.eye = car.pos + car.rot * V{-.283f, 1.109f, .176f};
            focus = cam.eye + car.rot * V{.02f, -.064f, -1.f} * 20;
            cam.fov = 67 + s * 7;
        } else {
            cam.eye = p + f * .42f + up * (1.08f + state.num("bounce") + .6f * grade);
            focus = p + f * 20 + up * (.45f + grade * 18);
            cam.fov = 65 + s * 15;
        }
    } else if (mode == 3) {
        cam.eye = p + f * 5.6f + side * 1.45f + up * (1.43f + grade * 5);
        focus = p + up * .62f;
        cam.fov = 45;
    }
    if (phase == "ready" || phase == "finish") {
        f = direction(state.num("heading"));
        side = cross(f, up);
        float orbit = phase == "finish" ? 2.5f : .83f + .18f * sinf(frame * .006f);
        cam.eye = p - f * (7.54f * cosf(orbit)) + side * (7.54f * sinf(orbit)) + up * (1.57f + grade * .6f);
        focus = p + up * .72f - (side * cosf(orbit) + f * sinf(orbit)) * 1.65f;
        cam.fov = phase == "finish" ? 37.5f : 34.5f;
    }
    cam.fov += state.num("surge") * 9;
    cam.forward = (focus - cam.eye).unit();
    cam.horizontal = Q::axis(cam.forward, -state.num("roll") * .0035f) * cross(cam.forward, up).unit();
    cam.vertical = cross(cam.horizontal, cam.forward);
}
void World::drive(const Input& input) {
    using namespace motorsport;
    const auto& c = data.at("circuit");
    auto phase = state.str("phase");
    bool pressedUse = input.use && !state.yes("useHeld");
    state["useHeld"] = input.use;
    bool automatic = state.yes("auto"), nitroPressed = false;
    for (auto& button : input.buttons) {
        auto event = data.at("bindings").str(button);
        if (event == "boost") nitroPressed = true;
        if (event == "view") state["camera"] = (state.integer("camera") + 1) % 4;
        if (event == "pilot") {
            automatic = !automatic;
            state["auto"] = automatic;
            state["demo"] = true;
        }
    }
    if (phase == "ready") {
        if (input.forward <= .01f && !automatic && !input.use) return;
        state["phase"] = "count";
        state["start"] = frame + 150;
        trigger("countdown");
    }
    if (frame < state.integer("start")) {
        state["count"] = state.integer("start") - frame;
        state["rpm"] = 1000 + std::max(0.f, input.forward) * 3100;
        poseCar();
        return;
    }
    if (phase != "running") {
        state["phase"] = "running";
        state["count"] = 0;
        trigger("depart");
    }
    constexpr float dt = 1.f / 60;
    float m = state.num("progress"), v = state.num("velocity"), h = state.num("heading");
    float slip = state.num("slip"), steer = state.num("steer");
    V center = course.point(m);
    V tangent = flat(course.point(m + 4) - course.point(m - 4)).unit();
    float grade = (course.point(m + 5).y - course.point(m - 5).y) / 10;
    float mag = fabsf(v), width = c.num("halfWidth");
    float gas = input.forward, stick = input.side;
    bool recover = pressedUse && frame > state.integer("start") + 2;
    if (recover) {
        v = mag = 0;
        player.feet = center;
        slip = steer = 0;
        h = angle(tangent);
        state["camHeading"] = h;
        state["penalty"] = state.integer("penalty") + 120;
        trigger("resetCar");
    }
    float maxTurn = std::min(2.3f / (1.f + .012f * mag), 16.4f / std::max(4.f, mag));
    float guide = 69;
    for (int i = 0; i < 21; ++i) {
        float d = 6.f * i, k = fabsf(course.bend(m + d));
        guide = std::min(guide, sqrtf(10.9f / std::max(.001f, k) + std::max(0.f, d - 10.f) * 20.f));
    }
    if (automatic) {
        float ahead = 6 + mag * .47f;
        V aim = flat(course.point(m + ahead) - player.feet).unit();
        float error = wrap(angle(aim) - h);
        stick = std::clamp(2 * mag * sinf(error) / ahead / maxTurn + error * .43f, -1.f, 1.f);
        gas = std::clamp((guide - mag) * .8f, -1.f, 1.f);
    }
    bool drift = input.jump && !automatic && v > 8.f;
    if (!automatic) {
        maxTurn = std::min(2.44f / (1.f + .009f * mag), 23.2f / std::max(4.f, mag));
        if (drift) {
            // A fixed lateral acceleration cap makes radius grow as speed squared.
            // Give the velocity vector its own drift turn rate (rad/s), even at
            // highway speed. Partial stick still selects a wider line.
            float driftTurn = std::min(2.2f, 2.95f / (1.f + .025f * mag));
            maxTurn = std::max(maxTurn, driftTurn);
        } else {
            stick = std::copysign(.7f * fabsf(stick) + .30f * stick * stick, stick);
        }
    }
    int bottles = state.integer("nitro"), boost = std::max(0, state.integer("boost") - 1);
    if (recover) boost = 0;
    if (nitroPressed && !recover && !automatic && !boost && bottles > 0 && v >= 0) {
        --bottles;
        boost = 132;
        trigger("nitro");
    }
    float charge = state.num("charge");
    bool brake = (v > 1 && gas < -.02f) || (v < -.8f && gas > .05f) || input.jump;
    float edge = fabsf(state.num("lateral"));
    bool curb = edge > width - .86f && edge < width + .18f;
    bool grass = edge >= width + .18f;
    float grip = grass ? .49f : curb ? .82f : 1.f;
    float response = fabsf(stick) < .01f ? .21f : .138f;
    if (!automatic) {
        if (fabsf(stick) < .01f)
            response = fabsf(slip) > .10f ? .32f : .26f;
        else if (stick * steer < 0)
            response = drift ? .38f : .32f;
        else if (drift)
            response = .245f;
    }
    steer += (stick - steer) * response;
    float accel =
        gas > 0 ? gas * (v < -.8f ? 15.f : std::max(3.2f, 9.55f - mag * .082f)) : gas * (v > 1 ? 15.2f : 4.6f);
    // Manual steering turns the velocity vector. Slip rotates the body into that
    // turn, so building or releasing slip never steers the path the other way.
    // The pace car retains its calibrated body-heading controller.
    float travel = automatic ? h : wrap(h - slip);
    accel = accel * grip - 9.8f * grade * dot(direction(travel), tangent);
    if (boost > 0 && gas >= 0) accel += 13.f * grip;
    float drag = .78f + .00071f * v * v + (grass ? 5 + mag * .18f : 0) + (drift ? 4.6f : 0);
    // Scrub speed progressively as the driver tightens the turn.
    if (drift) drag += .22f * std::max(0.f, mag - 12.f) * fabsf(steer);
    if (v > 1 && gas < 0 && v + accel * dt < 1) state["reverseWait"] = frame + 16;
    if (v <= 1 && v >= 0 && gas < 0 && frame < state.integer("reverseWait")) v = accel = 0;
    v = std::clamp(v + accel * dt, -12.f, boost ? 86.f : std::max(74.f, v - .24f));
    v = std::copysign(std::max(0.f, fabsf(v) - drag * dt), v);
    float rate = steer * maxTurn * std::clamp(v / 8, -1.f, 1.f) * grip;
    float desiredSlip = steer * sat((mag - 6) / 18) * (drift ? .36f : .053f + sat((mag - 24) / 34) * .047f);
    float slipStep = (desiredSlip - slip) * (drift ? .11f : .084f);
    slip += std::clamp(slipStep, -.032f, .032f);
    if (automatic) {
        h = wrap(h + rate * dt);
        travel = wrap(h - slip);
    } else {
        travel = wrap(travel + rate * dt);
        h = wrap(travel + slip);
    }
    V dir = direction(travel);
    player.feet += dir * (v * dt);
    // Project locally so an adjacent road or a teleport cannot skip sectors.
    int base = int(std::upper_bound(course.arc.begin(), course.arc.end(), m) - course.arc.begin()) - 1;
    int n = int(course.path.size());
    float best = 1e10f, next = m;
    V on = center, normal = cross(tangent, up);
    for (int j = base - 6; j <= base + 6; j++) {
        int i = (j + n) % n;
        V a = course.path[i], b = course.path[(i + 1) % n], u = flat(b - a);
        float t = sat(dot(flat(player.feet - a), u) / u.sq());
        V q = mix(a, b, t);
        float d = flat(q - player.feet).sq();
        if (d < best) {
            best = d;
            next = std::lerp(course.arc[i], course.arc[i + 1], t);
            on = q;
            normal = cross(u.unit(), up);
            tangent = u.unit();
        }
    }
    float lateral = dot(player.feet - on, normal);
    float shake = state.num("shake") * .87f;
    if (fabsf(lateral) > width + 1.12f) {
        float impact = mag * fabsf(dot(dir, normal));
        lateral = std::copysign(width + 1.08f, lateral);
        player.feet = on + normal * lateral;
        bool facing = dot(dir, tangent) >= 0;
        h = travel = angle(facing ? tangent : -tangent);
        dir = direction(travel);
        v *= std::max(.29f, .85f - impact * .028f);
        slip = 0;
        steer *= .25f;
        if (frame > state.integer("hitFrame") + 18 && mag > 3) {
            state["hits"] = state.integer("hits") + 1;
            state["hitFrame"] = frame;
            trigger("bump");
            shake = .089f;
        }
    }
    player.feet.y = on.y;
    player.grounded = true;
    player.velocity = dir * v;
    if (next >= course.length) next = 0;
    float diff = std::remainder(next - m, course.length);
    state["distance"] = state.num("distance") + diff;
    bool earning = drift && !grass && !boost && diff > .04f && fabsf(slip) > .108f &&
                   frame > state.integer("hitFrame", -100) + 18;
    if (earning && bottles < 3) {
        charge += dt * (.51f + std::min(.92f, fabsf(slip) * 2.2f)) * sat(mag / 14);
        if (charge >= 1) {
            bottles++;
            charge = bottles == 3 ? 0 : charge - 1;
            trigger("charged");
        }
    }
    state["drifting"] = earning;
    state["charge"] = charge;
    state["nitro"] = bottles;
    state["boost"] = boost;
    state["surge"] = std::lerp(state.num("surge"), boost ? 1.f : 0.f, .12f);
    int sector = state.integer("sector");
    int elapsed = frame - state.integer("start") + state.integer("penalty");
    int current = elapsed - state.integer("lapStart");
    state["elapsed"] = elapsed;
    state["current"] = current;
    if (diff > 0 && diff < 3 && sector < 2 && m < course.length * (sector + 1) / 3 &&
        next >= course.length * (sector + 1) / 3) {
        state["sector"] = ++sector;
        state["split"] = current;
        state["splitFrame"] = frame;
        trigger("split");
    }
    if (diff > 0 && diff < 3 && m > course.length * .9f && next < course.length * .1f && sector == 2 &&
        state.num("distance") > course.length * state.integer("lap") - 2) {
        int lap = state.integer("lap");
        state["lap" + std::to_string(lap)] = current;
        state["last"] = current;
        if (!state.integer("best") || current < state.integer("best")) state["best"] = current;
        state["sector"] = 0;
        state["lapStart"] = elapsed;
        state["lapFrame"] = frame;
        trigger("lap");
        if (lap >= c.integer("laps")) {
            state["phase"] = "finish";
            won = true;
            trigger("complete");
        } else {
            state["lap"] = lap + 1;
            state["current"] = 0;
        }
    }
    int gear = std::clamp(state.integer("gear"), 1, 6);
    constexpr float limits[] = {0, 17, 28, 39, 52, 64, 78};
    if (mag > limits[gear] * .975f && gear < 6) ++gear;
    if (gear > 1 && mag < limits[gear - 1] * .835f) --gear;
    if (gear != state.integer("gear") && state.integer("gear") > 0) {
        trigger("shift");
        state["shiftFrame"] = frame;
    }
    float rpm = std::clamp(950.f + mag / limits[gear] * 7100 + std::max(0.f, gas) * 265, 950.f, 8280.f);
    state["gear"] = v < -.2f ? -1 : gear;
    state["rpm"] = std::lerp(state.num("rpm"), rpm, .147f);
    state["load"] = gas;
    state["steer"] = steer;
    state["slip"] = slip;
    state["velocity"] = v;
    state["braking"] = brake;
    state["speed"] = int(fabsf(v) * 3.6f + .5f);
    state["heading"] = h;
    state["progress"] = next;
    state["lateral"] = lateral;
    state["guide"] = int(guide * 3.6f);
    state["wrong"] = dot(dir, tangent) * (v < 0 ? -1 : 1) < -.42f && mag > 2;
    state["bend"] = course.bend(next + std::max(18.f, mag));
    float follow = automatic ? h - slip * .22f : travel + slip * .12f;
    float tracking = drift ? .21f : .136f;
    state["camHeading"] = wrap(state.num("camHeading") + wrap(follow - state.num("camHeading")) * tracking);
    float roll = std::clamp(rate * v * .145f, -5.75f, 5.75f);
    state["roll"] = std::lerp(state.num("roll"), roll, .105f);
    state["dive"] = std::lerp(state.num("dive"), accel * .101f, .085f);
    state["wheel"] = atanf(rate * c.num("wheelbase") / std::max(mag, 1.f)) * (v < 0 ? -1 : 1);
    state["spin"] = wrap(state.num("spin") + v * dt / c.num("radius"));
    state["shake"] = std::max(shake, (curb ? .021f : grass ? .014f : .00065f) * sat(mag / 20));
    state["bounce"] = state.num("shake") * sinf(frame * 2.32f);
    state["scrub"] = sat(fabsf(slip) * 2.8f + fabsf(rate * v) * .031f + (grass ? .35f : 0) - .28f);
    poseCar();
}

// Quantized inputs are replayed by the same fixed-step solver on the results server.
// Rows: ticks, steering, pedal, buttons (1 drift, 2 boost, 4 recover).
J World::raceOperation(const J& op) {
    require(data.has("circuit"), "No active circuit");
    if (op.str("op") == "rival") {
        auto& track = op.at("samples");
        require(data.at("circuit").has("ghost") && track.array() && track.size() <= 6100, "Invalid rival");
        for (const auto& point : track.items())
            require(point.size() == 5, "Invalid rival sample");
        rival = track;
        poseCar();
        return true;
    }
    require(frame == 0 && state.str("phase") == "ready", "Replay needs a fresh race");
    A trace;
    int total = 0;
    for (const auto& row : op.at("inputs").items()) {
        int n = int(row[0].f()), steer = int(row[1].f()), gas = int(row[2].f()), bits = int(row[3].f());
        require(row.size() == 4 && n > 0 && n <= 36000 && steer >= -1000 && steer <= 1000 && gas >= -1000 &&
                    gas <= 1000 && bits >= 0 && bits < 8,
                "Bad input row");
        total += n;
        require(total <= 36000, "Race exceeds ten minutes");
        Input keys{steer * .001f, gas * .001f, false, bool(bits & 1), bool(bits & 4)};
        if (bits & 2) keys.buttons.push_back("N");
        for (int i = 0; i < n && !won; i++) {
            tick(keys);
            keys.buttons.clear();
            if (state.str("phase") == "running" || won) {
                int age = frame - state.integer("start");
                if (age % 6 == 0 || won) {
                    V p = player.feet;
                    trace.push_back(A{p.x, p.y, p.z, state.num("heading"), state.num("distance")});
                }
            }
        }
    }
    return J{{"won", won}, {"frame", frame}, {"state", state}, {"samples", trace}};
}
} // namespace hn
