#pragma once
// Single-player optical sport. Scores a visible disc under the centre of the lens.
namespace hn {
void World::galleryStep(const Input& in, bool advance) {
    auto& g = data.at("gallery");
    if (!g.object()) return;
    const auto &rigs = g.at("rigs"), &pads = g.at("targets");
    int count = int(rigs.size()), capacity = g.integer("capacity");
    if (!state.has("charge")) {
        state["charge"] = capacity;
        state["score"] = 0;
        state["combo"] = 0;
        state["selected"] = 0;
    }
    bool cinema = shot.has("sequence");
    auto view = camera();
    int current = state.integer("selected");
    require(current >= 0 && current < count, "Invalid instrument index");
    int change = frame - state.integer("change", -1000), cycle = frame - state.integer("cycle", -1000);
    int flash = frame - state.integer("flash", -1000);
    if (!cinema && advance) {
        if (!state.has("deadline")) state["deadline"] = frame + g.integer("duration");
        for (auto& key : in.buttons) {
            auto event = data.at("bindings").str(key);
            if (change < 32 || cycle < 57) break;
            if (event == "exchange") {
                change = 0;
                state["change"] = frame;
                trigger("switched");
            }
            if (event == "refresh" && state.integer("charge") < capacity) {
                cycle = 0;
                state["cycle"] = frame;
                trigger("refreshed");
            }
        }
        if (change == 16) state["selected"] = current = (current + 1) % count;
        if (cycle == 49) state["charge"] = capacity;
        if (in.use && change >= 32 && cycle >= 57 && flash >= (current ? 19 : 10) &&
            state.integer("charge") > 0) {
            state["charge"] = state.integer("charge") - 1;
            state["flash"] = frame;
            flash = 0;
            auto block = physics.cast(view.eye, view.forward, view.farPlane);
            float best = block ? block->distance : view.farPlane, ratio = 1;
            string chosen;
            for (auto& entry : pads.items()) {
                auto& pad = entity(entry.text());
                if (state.integer("cool_" + pad.id) > frame) continue;
                V n = pad.rot * front;
                float facing = dot(view.forward, n);
                if (facing < .05f) continue;
                float depth = dot(pad.pos - view.eye, n) / facing;
                if (depth <= 0 || depth >= best) continue;
                float fraction = (view.eye + view.forward * depth - pad.pos).len() / g.num("radius");
                if (fraction <= 1) {
                    chosen = pad.id;
                    best = depth;
                    ratio = fraction;
                }
            }
            if (!chosen.empty()) {
                int combo = std::min(5, state.integer("combo") + 1);
                int gain = (ratio < .22f ? 100 : ratio < .65f ? 65 : 35) * combo * (current ? 2 : 1);
                state["score"] = state.integer("score") + gain;
                state["combo"] = combo;
                state["cool_" + chosen] = frame + 90;
                state["lastHit"] = frame;
                state["lastPad"] = chosen;
                message = "+" + std::to_string(gain) + "    /    x" + std::to_string(combo);
                messageUntil = frame + 36;
                trigger("registered");
            } else {
                state["combo"] = 0;
                trigger("empty");
            }
        }
    }
    for (auto& entry : pads.items()) {
        auto& pad = entity(entry.text());
        int cool = state.integer("cool_" + pad.id) - frame;
        pad.rot = Q::euler(vec(pad.spec->at("rot")) + V{0, 90 * smooth(std::min(cool, 90 - cool) / 14.f), 0});
        pad.visible = cool <= 12 || cool >= 78;
    }
    if (g.has("wave")) {
        auto& ring = entity(g.str("wave"));
        int age = frame - state.integer("lastHit", -1000);
        ring.visible = !cinema && age >= 0 && age < 23 && state.has("lastPad");
        if (ring.visible) {
            auto& target = entity(state.str("lastPad"));
            ring.pos = target.pos + Q::euler(vec(target.spec->at("rot"))) * V{0, 0, .13f + .03f * age};
            ring.rot = Q::euler(vec(target.spec->at("rot"))) * Q::axis(right, pi / 2);
            ring.effectScale = .12f + 1.6f * smooth(age / 26.f);
        }
    }
    float t = frame / 60.f, moving = sat(player.velocity.len() / 3.f);
    float swing = sinf(pi * sat(change / 32.f)), service = sinf(pi * sat(cycle / 57.f));
    float lift = sinf(pi * sat(flash / 11.f));
    V offset = {.267f + .007f * moving * sinf(10 * t) - .093f * service,
                -.218f + .004f * sinf(2 * t) + .007f * moving * cosf(20 * t) - .43f * swing + .124f * service,
                .566f - .017f * lift};
    Q q = Q::euler({pitch, yaw, 0}) *
          Q::euler({-8 + lift * 2 + service * 14, 16 + service * 15, -6 - 28 * service + 25 * swing});
    V p = view.eye + view.forward * offset.z + view.horizontal * offset.x + view.vertical * offset.y;
    for (int i = 0; i < count; i++) {
        auto& rig = entity(rigs[i].text());
        auto& cell = entity(g.at("cells")[i].text());
        rig.visible = cell.visible = !cinema && current == i;
        rig.rot = cell.rot = q;
        rig.pos = p;
        float slide = smooth((cycle - 5) / 17.f) * (1 - smooth((cycle - 32) / 17.f));
        cell.rot = q * Q::euler({-16 * slide, -30 * slide, 24 * slide + 360 * smooth((cycle - 19) / 16.f)});
        cell.pos = p + q * V{-.295f * slide, -.10f - .135f * slide, .092f + .038f * slide};
    }
    auto& lamp = entity(g.str("pulse"));
    lamp.visible = !cinema && flash < 5;
    lamp.pos = view.eye + view.forward * .78f + view.vertical * .13f;
    if (!cinema) {
        int remaining = std::max(0, state.integer("deadline", frame + g.integer("duration")) - frame);
        state["seconds"] = (remaining + 59) / 60;
        objective = rigs[current].text() + "   " + std::to_string(state.integer("charge")) + " / " +
                    std::to_string(capacity) + "     |     " + std::to_string(state.integer("score")) +
                    " PTS     |     " + std::to_string(state.integer("seconds")) + " s";
        prompt = cycle < 57                     ? "POWER CELL"
                 : change < 32                  ? "SYNC"
                 : state.integer("charge") == 0 ? "T   /   POWER CELL"
                                                : "";
        if (!remaining && won && message.empty()) {
            message = "SCORE    " + std::to_string(state.integer("score"));
            messageUntil = frame + 3600;
        }
        if (!remaining && !won) {
            won = true;
            message = "SCORE    " + std::to_string(state.integer("score"));
            messageUntil = frame + 3600;
            trigger("completed");
        }
    }
}
} // namespace hn
