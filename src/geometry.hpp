#pragma once
#include "world.hpp"
#include "secondary.hpp"
namespace hn {
struct Vertex {
    V p, n;
    float u = 0, v = 0;
};
struct Mesh {
    vector<Vertex> vertices;
    vector<uint32_t> indices;
    V center;
    float radius = 0;
    size_t version = 0;
    void finish();
};
struct Material {
    V base = one, shallow{};
    float roughness = .76f, metal = 0, emission = 0, scale = 1, accent = 0, opacity = 1;
    int style = 0;
    string albedo, normal, orm;
};
struct Light {
    V pos, tint, dir;
    float range, cosAngle;
};
struct ShapeDelta {
    vector<V> position, normal;
};
struct NodePose {
    vector<float> morph;
    vector<string> names;
    string name;
    V p, scale = one;
    Q rot;
    M matrix;
    int parent = -1, mesh = -1, skin = -1;
    bool fixed = false;
};
struct Track {
    int node;
    string prop;
    int channel = -1;
    bool step, cubic = false;
    vector<float> time;
    vector<F4> values;
};
struct Clip {
    vector<Track> tracks;
    float duration = 0;
};
struct Primitive {
    int mesh, material;
};
struct Skin {
    vector<int> joints;
    vector<M> inverse;
};
struct Weights {
    std::array<int, 4> bones{};
    std::array<float, 4> weight{};
};
struct Model {
    J secondary;
    vector<NodePose> nodes;
    vector<vector<Primitive>> parts;
    vector<Skin> skins;
    std::map<int, vector<Weights>> weights;
    std::map<int, vector<ShapeDelta>> shapes;
    std::map<string, Clip> clips;
    vector<NodePose> sample(const string&, float, bool) const;
    vector<M> pose(const string& clip, float time, const J& anim = {}, int tick = 0,
                   vector<NodePose>* resolved = nullptr) const;
};
struct DrawPart {
    int mesh = -1, material = 0;
    M local;
    const J* definition = nullptr;
    vector<M> instances;
    std::map<std::pair<int, int>, int> skinMeshes;
    string model, hvg;
    bool shadow = true;
    float nearRange = 0, farRange = 0;
};
struct Draw {
    int mesh, material;
    bool shadow;
    vector<M> transforms;
};
struct Scene {
    mutable std::map<string, StrandState> motion;
    void follow(const Model&, const Entity&, int, vector<M>&) const;
    J wind(World&, const J&) const;
    vector<Mesh> meshes;
    size_t generation = 0, pageEpoch = 0, fixed = 0;
    vector<int> unused;
    std::map<string, size_t> tiles;
    const World* building = nullptr;
    void reconcile(const World& w);
    vector<Material> materials;
    std::map<string, string> embedded;
    std::map<string, Model> models;
    std::map<string, int> meshIds, surfaces;
    std::map<string, vector<DrawPart>> parts;
    vector<Light> lights;
    vector<Draw> draws;
    std::map<int, vector<Vertex>> deformed;
    size_t instanceCount = 0, culled = 0;
    struct Page {
        V center;
        float radius, error;
        uint64_t offset;
        int vertices, indices;
        std::array<int, 2> children{-1, -1};
    };
    struct Tree {
        fs::path file;
        vector<Page> nodes;
        int original;
    };
    using PageKey = std::pair<string, int>;
    struct Cached {
        int mesh;
        size_t used;
    };
    std::map<string, Tree> hierarchies;
    std::map<PageKey, Cached> resident;
    size_t pageClock = 0, pageReads = 0, pageEvictions = 0, pageBytes = 0;
    bool blockGeometry = false;
    std::map<PageKey, Mesh> staging;
    std::set<PageKey> wantedGeometry;
    std::map<std::pair<string, size_t>, vector<int>> lastCut;
#ifndef __EMSCRIPTEN__
    std::map<PageKey, std::future<Mesh>> geometryJobs;
#endif
    void acceptGeometry(const PageKey& key, const fs::path& file);
    J virtualStats = J::obj();
    void openGeometry(const string& id, const fs::path& path);
    void virtualDraw(const World& w, float aspect, bool full, int height);
    int avatar = -1, cloth = 0;
    void prepareAvatars();
    void drawPeers(const World&);
    Scene() = default;
    explicit Scene(const World& world);
    int addMesh(Mesh m);
    int makeMesh(const J& spec);
    void addPart(const Entity& e, const J& d, M local);
    Model loadModel(const fs::path& file, const string& id);
    void collect(const World& world, float aspect, bool full = false, int height = 720);
    J audit(const World& w) const;
    J skeleton(World&, const string&, const J& anchors = {}) const;
};
} // namespace hn
