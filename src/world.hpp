#pragma once
#include "physics.hpp"
#include <set>
#ifndef __EMSCRIPTEN__
#include <future>
#endif

namespace hn {
struct Entity {
    string id, cell;
    const J* spec = nullptr;
    V pos;
    Q rot;
    bool loaded = false, visible = true;
    float effectScale = 1.f;
    vector<int> colliders;
    int dynamic = -1;
    string clip;
    J anim = J::obj();
    int clipStart = 0;
    M transform() const { return M::pose(pos, rot, vec(spec->at("scale"), one) * effectScale); }
};
struct Camera {
    V eye, forward = front, horizontal = right, vertical = up;
    float fov = 65, farPlane = 750;
};
struct AudioEvent {
    string asset;
    float db;
    bool loop;
    string entity;
    float range = 1;
};
struct Input {
    float side = 0, forward = 0;
    bool sprint = false, jump = false, use = false;
    vector<string> buttons{};
};
// A shared normalized clock keeps clips of different lengths in phase.
inline double blendPhase(const J& control, int elapsed) {
    double period = control.at("period").real(), phase = control.at("phase").real();
    require(period >= 1 && phase >= 0 && phase < 1, "Invalid blend clock");
    return phase + double(elapsed) / period;
}
struct MotionBank;
class World {
    std::map<string, std::shared_ptr<MotionBank>> banks;
    MotionBank& motionBank(const Entity&);
    void match(Entity&, const J&);
    void driveMotion(Entity&);
    void blendSpace(Entity&, const J&);
    void driveBlend(Entity&);
    void blendEvents();
    void addEntities(const J& dict, const string& cell);
    void addColliders(Entity& e, const J& spec, V position, Q rotation);
    void animate(Entity& e);
    void sensors(bool use);
    void updateTravel();
    void syncBodies();

  public:
    J data;
    string local;
    J remote = J::obj();
    fs::path folder;
    Physics physics;
    Character player;
    std::map<string, Entity> entities;
    std::set<string> loaded;
    vector<AudioEvent> sounds;
    J timers = J::obj(), touching = J::obj();
    J state = J::obj(), inside = J::obj(), fired = J::obj(), events = J::list(), travel = J::obj(),
      loops = J::obj(), shot = J::obj();
    string objective, prompt, message;
    int frame = 0, messageUntil = 0;
    V spawn;
    float pitch = 0, yaw = 0;
    bool won = false, paused = false, hud = true;
    explicit World(J project, fs::path dir, const J& save = {});
    World(const World&) = delete;
    World& operator=(const World&) = delete;
    const J& settings() const { return data.at("world"); }
    fs::path asset(const string& name) const;
    Entity& entity(const string& id);
    void stream();
    struct Page {
        J values;
        int bytes;
        size_t serial;
    };
    std::map<string, Page> pages;
    std::set<string> wanted;
    std::set<string> lastCenters, sensorIds;
    vector<V> observers;
#ifndef __EMSCRIPTEN__
    std::map<string, std::future<J>> reading;
#endif
    size_t reads = 0, drops = 0, resident = 0, peak = 0, pageEpoch = 0;
    void install(const string& key, J page);
    void pump(bool wait = false);
    J streamInfo() const;
    bool ready(V pos) const;
    string address(V pos, int x = 0, int z = 0) const;
    struct Track {
        vector<V> path;
        vector<float> arc;
        float length = 0;
        V point(float metres) const;
        float bend(float metres) const;
    } course;
    J rival;
    J raceOperation(const J&);
    void startRace();
    void drive(const Input&);
    void poseCar();
    void raceCamera(Camera&) const;
    void galleryStep(const Input& input, bool advance);
    struct Sprite2 {
        int width = 0, height = 0, ticks = 0;
        vector<vector<uint32_t>> frames;
    };
    std::map<string, Sprite2> sprites2;
    vector<string> tiles2;
    J layer2 = J::obj();
    void start2();
    void move2(const Input&);
    void edit2(const J&);
    vector<uint32_t> draw2(int width, int height, bool bgra = false) const;
    void moveAvatar(const Input& input);
    void guest(const Input& input);
    void replicate(const J& state, const string& id);
    void look(const J& angles);
    void tick(Input input);
    Camera camera() const;
    const J& sequence() const;
    int playhead() const;
    string caption() const;
    void stopSequence();
    void playSequence(const J&, int);
    void sequenceStep(bool cues, int depth = 0);
    void cinemaCamera(Camera&) const;
    void trigger(const string& name, const string& target = "", int depth = 0);
    void action(const J& a, int depth = 0);
    J snapshot() const;
    J status() const;
    J query(const J& op);
    J route(V start, const string& goal) const;
};
} // namespace hn
