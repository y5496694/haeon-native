// Single-writer authoritative simulation. The transport supplies inputs, never poses.
#include "world.hpp"
#include <iostream>
namespace hn {
struct Peer {
    Character body;
    float pitch, yaw;
    V spawn;
    J inside = J::obj();
    string prompt;
    int ack = 0;
    void activate(World& w) const {
        w.player = body;
        w.spawn = spawn;
        w.inside = inside;
        w.yaw = yaw;
        w.pitch = pitch;
        w.prompt = prompt;
    }
    void capture(World& w) {
        body = w.player;
        spawn = w.spawn;
        inside = w.inside;
        yaw = w.yaw;
        pitch = w.pitch;
        prompt = w.prompt;
    }
    J state() const {
        return {{"at", body.feet.json()},
                {"look", A{pitch, yaw}},
                {"velocity", body.velocity.json()},
                {"grounded", body.grounded},
                {"ack", ack},
                {"prompt", prompt}};
    }
};
struct Room {
    World w;
    std::map<string, Peer> peers;
    Peer initial;
    explicit Room(const fs::path& folder) : w(readJson(folder / "game.json"), folder) { initial.capture(w); }
    J advance(const J& packet) {
        auto& users = packet.at("players");
        require(users.object() && users.size() <= 32, "Invalid player count");
        std::erase_if(peers, [&](const auto& entry) { return !users.has(entry.first); });
        for (auto& [id, msg] : users.fields()) {
            if (!peers.contains(id)) {
                auto& p = peers[id] = initial;
                if (peers.size() > 1) p.body.feet.x += (peers.size() - 1) * .85f;
            }
            peers.at(id).ack = msg.integer("seq");
        }
        for (int i = 0; i < std::clamp(packet.integer("frames", 3), 1, 6) && !w.won; i++) {
            w.observers.clear();
            for (auto& [id, p] : peers)
                w.observers.push_back(p.body.feet);
            bool first = true;
            for (auto& [id, p] : peers) {
                auto& msg = users.at(id);
                p.activate(w);
                w.look(msg.at("look"));
                Input input{msg.at("move")[0].f(), msg.at("move")[1].f(), msg.yes("sprint"),
                            i == 0 && msg.yes("jump"), i == 0 && msg.yes("use")};
                if (!i)
                    for (auto& button : msg.at("buttons").items())
                        if (w.data.at("bindings").has(button.text())) input.buttons.push_back(button.text());
                if (first)
                    w.tick(input);
                else if (!w.won)
                    w.guest(input);
                p.capture(w);
                first = false;
            }
        }
        J players = J::obj(), sounds = J::list();
        for (auto& [id, p] : peers)
            players[id] = p.state();
        for (auto& s : w.sounds)
            sounds.push(J{{"asset", s.asset}, {"db", s.db}, {"loop", s.loop}});
        w.sounds.clear();
        J snapshot = w.snapshot();
        for (auto key :
             {"inside", "fired", "timers", "touching", "spawn", "at", "look", "velocity", "grounded"})
            snapshot.erase(key);
        return {{"players", players},
                {"world", snapshot},
                {"sounds", sounds},
                {"message", w.frame < w.messageUntil ? w.message : ""},
                {"tiles", w.pages.size()}};
    }
};
int serve(const fs::path& folder) {
    try {
        Room room(folder);
        std::cout << J{{"ok", true}, {"revision", room.w.data.str("revision")}}.dump() << std::endl;
        string line;
        while (std::getline(std::cin, line)) {
            auto packet = J::parse(line);
            if (packet.yes("reset")) return 0;
            std::cout << room.advance(packet).dump() << std::endl;
        }
        return 0;
    } catch (std::exception& e) {
        std::cout << J{{"error", e.what()}}.dump() << std::endl;
        return 2;
    }
}
} // namespace hn
#ifdef _WIN32
int wmain(int argc, wchar_t** argv) {
    return argc == 2 ? hn::serve(argv[1]) : 2;
}
#else
int main(int argc, char** argv) {
    return argc == 2 ? hn::serve(argv[1]) : 2;
}
#endif
