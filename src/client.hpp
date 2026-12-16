#pragma once
#include "world.hpp"
namespace hn {
// Only the game thread touches this state. Platform transports exchange immutable JSON.
struct Client {
    int seq = 0, zone = -1;
    Input input{};
    void sample(const Input& k) {
        input.side = k.side;
        input.forward = k.forward;
        input.sprint = k.sprint;
        input.jump |= k.jump;
        input.use |= k.use;
        for (auto& button : k.buttons)
            if (std::find(input.buttons.begin(), input.buttons.end(), button) == input.buttons.end())
                input.buttons.push_back(button);
    }
    string request(const World& w) {
        J keys = J::list();
        for (auto& key : input.buttons)
            keys.push(key);
        J msg{{"move", A{input.side, input.forward}},
              {"jump", input.jump},
              {"use", input.use},
              {"sprint", input.sprint},
              {"buttons", keys},
              {"seq", ++seq}};
        if (!w.local.empty()) msg["look"] = A{w.pitch, w.yaw};
        input.jump = input.use = false;
        input.buttons.clear();
        return J{{"revision", w.data.str("revision")}, {"input", msg}}.dump();
    }
    void receive(World& w, const string& raw) {
        auto response = J::parse(raw);
        auto id = response.str("id");
        require(!id.empty() && response.at("players").at(id).integer("ack") == seq,
                "Invalid server acknowledgment");
        w.replicate(response, id);
        zone = response.integer("zone", -1);
    }
};
} // namespace hn
