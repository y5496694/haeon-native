#include "geometry.hpp"
#include <cstring>
#include <functional>

namespace hn {
namespace {
template <class T> T readAt(std::string_view data, size_t offset) {
    require(offset <= data.size() && sizeof(T) <= data.size() - offset, "Truncated GLB");
    T value;
    std::memcpy(&value, data.data() + offset, sizeof(value));
    return value;
}
M matrix(const vector<float>& v, size_t k) {
    auto col = [&](int j) { return V{v.at(k + j), v.at(k + j + 1), v.at(k + j + 2)}; };
    return {col(0), col(4), col(8), col(12)};
}
struct Glb {
    J root;
    string bytes;
    std::string_view payload;
    explicit Glb(const fs::path& file) : bytes(bytesOf(file)) {
        require(bytes.substr(0, 4) == "glTF" && readAt<uint32_t>(bytes, 4) == 2 &&
                    readAt<uint32_t>(bytes, 8) == bytes.size(),
                "Expected GLB 2");
        auto len = readAt<uint32_t>(bytes, 12);
        require(readAt<uint32_t>(bytes, 16) == 0x4e4f534a && size_t(len) + 28 <= bytes.size(),
                "Missing GLB JSON");
        root = J::parse(std::string_view(bytes).substr(20, len));
        size_t offset = 20ull + len;
        auto size = readAt<uint32_t>(bytes, offset);
        require(readAt<uint32_t>(bytes, offset + 4) == 0x004e4942 && size <= bytes.size() - offset - 8,
                "Missing GLB data");
        payload = std::string_view(bytes).substr(offset + 8, size);
    }
    std::string_view view(int index) const {
        auto& v = root.at("bufferViews")[index];
        auto at = size_t(v.integer("byteOffset")), size = size_t(v.integer("byteLength"));
        require(v.object() && v.integer("buffer") == 0 && at <= payload.size() && size <= payload.size() - at,
                "GLB view out of range");
        return payload.substr(at, size);
    }
    vector<float> values(int index, int components) const {
        auto& a = root.at("accessors")[index];
        int viewIndex = a.integer("bufferView", -1);
        auto data = view(viewIndex);
        int code = a.integer("componentType");
        auto type = a.str("type");
        require(type == (components == 1    ? "SCALAR"
                         : components == 16 ? "MAT4"
                                            : "VEC" + std::to_string(components)) &&
                    !a.has("sparse"),
                "Unsupported GLB accessor layout");
        size_t width = code == 5126 || code == 5125 ? 4 : code == 5122 || code == 5123 ? 2 : 1;
        size_t stride = root.at("bufferViews")[viewIndex].integer("byteStride", int(components * width));
        size_t start = a.integer("byteOffset"), n = a.integer("count");
        bool normalized = a.yes("normalized");
        require(n <= 16000000 && stride >= width * components && start <= data.size() && n > 0 &&
                    (n - 1) * stride + width * components <= data.size() - start,
                "Invalid accessor extent");
        vector<float> out;
        out.reserve(n * components);
        for (size_t i = 0; i < n; i++)
            for (int j = 0; j < components; j++) {
                size_t offset = start + i * stride + j * width;
                float f = 0;
                switch (code) {
                case 5126:
                    f = readAt<float>(data, offset);
                    break;
                case 5125:
                    f = float(readAt<uint32_t>(data, offset));
                    break;
                case 5123:
                    f = readAt<uint16_t>(data, offset) / (normalized ? 65535.f : 1.f);
                    break;
                case 5122:
                    f = readAt<int16_t>(data, offset) / (normalized ? 32767.f : 1.f);
                    break;
                case 5121:
                    f = readAt<uint8_t>(data, offset) / (normalized ? 255.f : 1.f);
                    break;
                case 5120:
                    f = readAt<int8_t>(data, offset) / (normalized ? 127.f : 1.f);
                    break;
                default:
                    throw std::runtime_error("Unknown glTF scalar");
                }
                require(std::isfinite(f), "Non-finite mesh value");
                out.push_back(f);
            }
        return out;
    }
};
} // namespace
Model Scene::loadModel(const fs::path& file, const string& name) {
    Glb glb(file);
    auto& data = glb.root;
    Model m;
    auto texture = [&](const J& desc) {
        if (!desc.has("index")) return string{};
        auto& ref = data.at("textures")[desc.integer("index")];
        int index = ref.integer("source", -1);
        auto& img = data.at("images")[index];
        string key = "@" + name + "/" + std::to_string(index);
        embedded[key] = string(glb.view(img.integer("bufferView", -1)));
        return key;
    };
    int base = int(materials.size());
    for (auto& src : data.at("materials").items()) {
        auto& pbr = src.at("pbrMetallicRoughness");
        Material mat;
        mat.base = vec(pbr.at("baseColorFactor"), one);
        mat.metal = pbr.num("metallicFactor", 1);
        mat.roughness = pbr.num("roughnessFactor", 1);
        mat.albedo = texture(pbr.at("baseColorTexture"));
        mat.normal = texture(src.at("normalTexture"));
        mat.orm = texture(pbr.at("metallicRoughnessTexture"));
        mat.emission = vec(src.at("emissiveFactor")).len();
        mat.opacity = pbr.at("baseColorFactor")[3].f(1);
        materials.push_back(mat);
    }
    for (auto& mesh : data.at("meshes").items()) {
        vector<Primitive> primitives;
        for (auto& prim : mesh.at("primitives").items()) {
            require(prim.integer("mode", 4) == 4, "Expected triangle primitive");
            Mesh geom;
            auto& attr = prim.at("attributes");
            auto pos = glb.values(attr.integer("POSITION", -1), 3);
            auto opt = [&](string id, int n) {
                return attr.has(id) ? glb.values(attr.integer(id), n) : vector<float>{};
            };
            auto normal = opt("NORMAL", 3), uv = opt("TEXCOORD_0", 2), weights = opt("WEIGHTS_0", 4),
                 joints = opt("JOINTS_0", 4);
            vector<Weights> influence;
            for (size_t i = 0; i < pos.size() / 3; i++) {
                Vertex v;
                v.p = {pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]};
                if (!normal.empty()) v.n = {normal.at(i * 3), normal.at(i * 3 + 1), normal.at(i * 3 + 2)};
                if (!uv.empty()) {
                    v.u = uv.at(i * 2);
                    v.v = uv.at(i * 2 + 1);
                }
                geom.vertices.push_back(v);
                if (!weights.empty()) {
                    Weights w;
                    float sum = 0;
                    for (int k = 0; k < 4; k++) {
                        w.bones[k] = int(joints.at(i * 4 + k));
                        w.weight[k] = weights.at(i * 4 + k);
                        sum += w.weight[k];
                    }
                    require(sum > 0, "Empty joint weights");
                    for (float& t : w.weight)
                        t /= sum;
                    influence.push_back(w);
                }
            }
            if (prim.has("indices")) {
                for (auto f : glb.values(prim.integer("indices"), 1)) {
                    require(f >= 0 && f < geom.vertices.size() && f == floorf(f), "GLB index out of range");
                    geom.indices.push_back(uint32_t(f));
                }
            } else
                for (uint32_t i = 0; i < geom.vertices.size(); i++)
                    geom.indices.push_back(i);
            require(geom.indices.size() % 3 == 0, "Invalid triangle count");
            if (normal.empty()) {
                for (size_t i = 0; i < geom.indices.size(); i += 3) {
                    auto& a = geom.vertices[geom.indices[i]];
                    auto& b = geom.vertices[geom.indices[i + 1]];
                    auto& c = geom.vertices[geom.indices[i + 2]];
                    auto n = cross(b.p - a.p, c.p - a.p);
                    a.n += n;
                    b.n += n;
                    c.n += n;
                }
                for (auto& v : geom.vertices)
                    v.n = v.n.unit();
            }
            int id = addMesh(std::move(geom));
            if (!influence.empty()) m.weights[id] = std::move(influence);
            int mat = prim.has("material") ? base + prim.integer("material") : 0;
            require(mat >= 0 && size_t(mat) < materials.size(), "GLB material missing");
            primitives.push_back({id, mat});
        }
        m.parts.push_back(std::move(primitives));
    }
    for (auto& nd : data.at("nodes").items()) {
        NodePose p;
        p.p = vec(nd.at("translation"));
        p.scale = vec(nd.at("scale"), one);
        auto& rot = nd.at("rotation");
        p.rot = Q{vec(rot), rot[3].f(1)}.unit();
        p.mesh = nd.integer("mesh", -1);
        p.skin = nd.integer("skin", -1);
        if (nd.has("matrix")) {
            vector<float> a;
            for (auto& n : nd.at("matrix").items())
                a.push_back(n.f());
            p.fixed = true;
            p.matrix = matrix(a, 0);
        }
        m.nodes.push_back(p);
    }
    for (size_t i = 0; i < m.nodes.size(); i++)
        for (auto& child : data.at("nodes")[i].at("children").items()) {
            auto& c = m.nodes.at(size_t(child.real()));
            require(c.parent < 0, "Invalid node parent");
            c.parent = int(i);
        }
    for (auto& sk : data.at("skins").items()) {
        Skin s;
        for (auto& joint : sk.at("joints").items())
            s.joints.push_back(int(joint.real()));
        s.inverse.resize(s.joints.size());
        if (sk.has("inverseBindMatrices")) {
            auto values = glb.values(sk.integer("inverseBindMatrices"), 16);
            for (size_t i = 0; i < s.joints.size(); i++)
                s.inverse[i] = matrix(values, i * 16);
        }
        m.skins.push_back(std::move(s));
    }
    int count = 0;
    for (auto& anim : data.at("animations").items()) {
        Clip clip;
        for (auto& ch : anim.at("channels").items()) {
            auto& sampler = anim.at("samplers")[ch.integer("sampler")];
            auto& target = ch.at("target");
            Track t;
            t.prop = target.str("path");
            t.node = target.integer("node", -1);
            auto mode = sampler.str("interpolation", "LINEAR");
            require(mode == "STEP" || mode == "LINEAR", "Unsupported animation interpolation");
            t.step = mode == "STEP";
            require(t.prop == "translation" || t.prop == "scale" || t.prop == "rotation",
                    "Expected a transform track");
            int width = t.prop == "rotation" ? 4 : 3;
            t.time = glb.values(sampler.integer("input"), 1);
            auto out = glb.values(sampler.integer("output"), width);
            require(std::is_sorted(t.time.begin(), t.time.end()) && out.size() == t.time.size() * width,
                    "Invalid clip keys");
            for (size_t i = 0; i < out.size(); i += width)
                t.values.emplace_back(out[i], out[i + 1], out[i + 2], width == 4 ? out[i + 3] : 0);
            clip.duration = std::max(clip.duration, t.time.back());
            clip.tracks.push_back(std::move(t));
        }
        m.clips[anim.str("name", "Animation" + std::to_string(count++))] = std::move(clip);
    }
    m.pose("", 0);
    return m;
}
vector<M> Model::pose(const string& name, float time) const {
    auto frame = nodes;
    if (!name.empty()) {
        auto& clip = clips.at(name);
        float current = clip.duration > 0 ? fmodf(time, clip.duration) : 0;
        for (auto& t : clip.tracks) {
            auto& node = frame.at(t.node);
            auto it = std::upper_bound(t.time.begin(), t.time.end(), current);
            size_t a = it == t.time.begin() ? 0 : size_t(it - t.time.begin() - 1),
                   b = std::min(t.time.size() - 1, a + 1);
            float u =
                a == b || t.step ? 0 : sat((current - t.time[a]) / std::max(1e-8f, t.time[b] - t.time[a]));
            auto x = t.values[a], y = t.values[b];
            if (t.prop == "rotation")
                node.rot = slerp({x.xyz(), x.w}, {y.xyz(), y.w}, u);
            else if (t.prop == "translation")
                node.p = mix(x.xyz(), y.xyz(), u);
            else
                node.scale = mix(x.xyz(), y.xyz(), u);
        }
    }
    vector<M> poses(nodes.size());
    vector<int> visited(nodes.size());
    std::function<void(size_t, int)> visit = [&](size_t i, int depth) {
        if (visited.at(i) == 2) return;
        require(!visited[i] && depth < 256, "Invalid model hierarchy");
        visited[i] = 1;
        auto& n = frame[i];
        M local = n.fixed ? n.matrix : M::pose(n.p, n.rot, n.scale);
        if (n.parent >= 0) {
            visit(n.parent, depth + 1);
            local = poses[n.parent] * local;
        }
        poses[i] = local;
        visited[i] = 2;
    };
    for (size_t i = 0; i < frame.size(); i++)
        visit(i, 0);
    return poses;
}
} // namespace hn
