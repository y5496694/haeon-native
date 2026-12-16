#pragma once
#include "world.hpp"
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
struct NodePose {
    V p, scale = one;
    Q rot;
    M matrix;
    int parent = -1, mesh = -1, skin = -1;
    bool fixed = false;
};
struct Track {
    int node;
    string prop;
    bool step;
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
    vector<NodePose> nodes;
    vector<vector<Primitive>> parts;
    vector<Skin> skins;
    std::map<int, vector<Weights>> weights;
    std::map<string, Clip> clips;
    vector<M> pose(const string& clip, float time) const;
};
struct DrawPart {
    int mesh = -1, material = 0;
    M local;
    const J* definition = nullptr;
    vector<M> instances;
    std::map<std::pair<int, int>, int> skinMeshes;
    string model;
    bool shadow = true;
    float nearRange = 0, farRange = 0;
};
struct Draw {
    int mesh, material;
    bool shadow;
    vector<M> transforms;
};
struct Scene {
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
    explicit Scene(const World& world);
    int addMesh(Mesh m);
    int makeMesh(const J& spec);
    void addPart(const Entity& e, const J& d, M local);
    Model loadModel(const fs::path& file, const string& id);
    void collect(const World& world, float aspect, bool full = false);
    J audit(const World& w) const;
};
} // namespace hn
