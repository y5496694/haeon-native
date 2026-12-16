// Single-writer authoritative simulation. The transport supplies inputs, never poses.
#include "world.hpp"
#include <iostream>
#include "roster.hpp"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
namespace hn {
struct Peer {
    Character body;
    float pitch, yaw;
    V spawn;
    J inside = J::obj();
    string prompt;
    int ack = 0, slot = 0;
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
    void restore(const J& s) {
        body.feet = vec(s.at("at"));
        body.velocity = vec(s.at("velocity"));
        body.grounded = s.yes("grounded");
        spawn = vec(s.at("spawn"), spawn);
        yaw = s.at("look")[1].f();
        pitch = s.at("look")[0].f();
        inside = s.at("inside");
        prompt = s.str("prompt");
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
    explicit Room(const fs::path& folder, const J& save) : w(readJson(folder / "game.json"), folder, save) {
        initial.capture(w);
        if (save.object()) {
            initial.spawn = initial.body.feet = vec(w.settings().at("spawn"), {0, 1, 6});
            initial.body.velocity = {};
            initial.body.grounded = false;
            initial.inside = J::obj();
            initial.prompt = "";
            w.message = save.str("notice");
            w.messageUntil = save.integer("noticeUntil");
            initial.pitch = w.settings().at("look")[0].f();
            initial.yaw = w.settings().at("look")[1].f();
        }
    }
    string binary;
    J advance(const J& packet) {
        binary.clear();
        bool compact = packet.yes("binary");
        Roster wire;
        auto& users = packet.at("players");
        require(users.object() && users.size() <= 512, "Invalid player count");
        // A profile can leave and return between two simulation ticks.
        // Explicit checkpoints take priority over stale in-memory avatars.
        std::erase_if(peers, [&](const auto& entry) {
            return !users.has(entry.first) || packet.at("restore").has(entry.first);
        });
        std::set<int> occupied;
        for (auto& [_, peer] : peers)
            occupied.insert(peer.slot);
        // During a hot restart, surviving peers retain their spawn slots.
        // A new login has no slot reservation, even if it resumed a disk profile.
        const auto& reserved = packet.at("slots");
        for (auto& [id, number] : reserved.fields()) {
            int preferred = packet.at("slots").integer(id, -1);
            require(users.has(id) && preferred >= 0 && preferred < 512 && occupied.insert(preferred).second,
                    "Invalid reserved player slot");
        }
        int slot = 0;
        for (auto& [id, msg] : users.fields()) {
            if (!peers.contains(id)) {
                auto& p = peers[id] = initial;
                while (occupied.contains(slot))
                    ++slot;
                p.slot = reserved.has(id) ? reserved.integer(id) : slot++;
                auto& starts = w.settings().at("playerSpawns");
                if (starts.size())
                    p.spawn = p.body.feet = vec(starts[p.slot % starts.size()]);
                else if (p.slot) {
                    // Fill concentric squares so late joiners stay close to the authored spawn.
                    int ring = int(ceilf((sqrtf(float(p.slot + 1)) - 1) / 2));
                    int k = p.slot - (2 * ring - 1) * (2 * ring - 1);
                    int side = k / (2 * ring), offset = k % (2 * ring) - ring;
                    V step = side == 0   ? V{float(ring), 0, float(offset)}
                             : side == 1 ? V{float(-offset), 0, float(ring)}
                             : side == 2 ? V{float(-ring), 0, float(-offset)}
                                         : V{float(offset), 0, float(-ring)};
                    p.spawn = p.body.feet = p.spawn + step * w.settings().num("spawnSpacing", .85f);
                }
                if (packet.at("restore").has(id)) p.restore(packet.at("restore").at(id));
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
            if (compact)
                wire.add(id, p, packet.yes("persist"));
            else
                players[id] = p.state();
        for (auto& s : w.sounds)
            sounds.push(J{{"asset", s.asset}, {"db", s.db}, {"loop", s.loop}});
        w.sounds.clear();
        J snapshot = w.snapshot();
        J privateState;
        if (compact && packet.yes("persist")) {
            privateState = J::obj();
            privateState["notice"] = w.message;
            privateState["noticeUntil"] = w.messageUntil;
            auto& slots = privateState["hostSlots"] = J::list();
            for (auto& [id, p] : peers)
                slots.push(p.slot);
            for (auto name :
                 {"inside", "fired", "timers", "touching", "spawn", "at", "look", "velocity", "grounded"})
                if (snapshot.has(name)) privateState[name] = snapshot.at(name);
        } else if (packet.yes("persist")) {
            privateState = J{{"world", snapshot}, {"peers", J::obj()}};
            for (auto& [id, p] : peers) {
                J state = players.at(id);
                state["inside"] = p.inside;
                state["spawn"] = p.spawn.json();
                privateState["peers"][id] = state;
            }
        }
        for (auto key :
             {"inside", "fired", "timers", "touching", "spawn", "at", "look", "velocity", "grounded"})
            snapshot.erase(key);
        J envelope{{"checkpoint", privateState},
                   {"players", players},
                   {"world", snapshot},
                   {"sounds", sounds},
                   {"message", w.frame < w.messageUntil ? w.message : ""},
                   {"tiles", w.pages.size()}};
        if (compact) binary = wire.finish(envelope, packet.at("interest").real());
        return envelope;
    }
};
int serve(const fs::path& folder, const fs::path& checkpoint) {
    try {
#ifdef _WIN32
        _setmode(_fileno(stdout), _O_BINARY);
        _setmode(_fileno(stdin), _O_BINARY);
#endif
        std::ios::sync_with_stdio(false);
        std::cin.tie(nullptr);
        Room room(folder, checkpoint.empty() ? J{} : readJson(checkpoint));
        std::cout << J{{"ok", true}, {"revision", room.w.data.str("revision")}}.dump() << std::endl;
        string line;
        while (std::getline(std::cin, line)) {
            auto packet = J::parse(line);
            if (packet.yes("reset")) return 0;
            auto head = room.advance(packet).dump();
            std::cout << head << '\n';
            if (!room.binary.empty()) std::cout.write(room.binary.data(), std::streamsize(room.binary.size()));
            std::cout.flush();
        }
        return 0;
    } catch (std::exception& e) {
        std::cout << J{{"error", e.what()}}.dump() << std::endl;
        return 2;
    }
}
} // namespace hn
namespace fs = std::filesystem;
#ifdef _WIN32
int wmain(int argc, wchar_t** argv) {
    return argc == 2 || argc == 3 ? hn::serve(argv[1], argc == 3 ? fs::path(argv[2]) : fs::path{}) : 2;
}
#else
int main(int argc, char** argv) {
    return argc == 2 || argc == 3 ? hn::serve(argv[1], argc == 3 ? fs::path(argv[2]) : fs::path{}) : 2;
}
#endif
