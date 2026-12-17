// Native GLES 3 renderer used by both mobile platforms. No DOM or JavaScript runtime.
#include "runtime.hpp"
#include "geometry.hpp"
#include "client.hpp"
#include "checks.hpp"
#if !defined(__APPLE__)
#include <GLES3/gl3.h>
#else
#include <OpenGLES/ES3/gl.h>
#endif
namespace hn::mobile {
namespace {
struct Buffer {
    GLuint vertex = 0, index = 0;
    size_t version = 0;
};
struct Player {
    std::unique_ptr<World> w;
    std::unique_ptr<Scene> scene;
    fs::path savePath;
    vector<Buffer> buffers;
    std::map<string, GLuint> textures;
    std::map<string, GLint> locations;
    string keys;
    Client client;
    bool online = false;
    int reported = -1;
    string reportedState;
    GLuint program = 0, instances = 0, depth = 0, empty = 0, fb = 0;
    int dim = 1024;
    double lag = 0;
    int pending = 0;
    GLint loc(const string& name) {
        if (!locations.contains(name)) locations[name] = glGetUniformLocation(program, name.c_str());
        return locations[name];
    }
    void i(const string& key, int x) { glUniform1i(loc(key), x); }
    void f(const string& key, float x) { glUniform1f(loc(key), x); }
    void v(const string& key, V c) { glUniform3f(loc(key), c.x, c.y, c.z); }
    void bind(int slot, GLuint texture) {
        glActiveTexture(GL_TEXTURE0 + slot);
        glBindTexture(GL_TEXTURE_2D, texture);
    }
    GLuint depthTexture(int n) {
        GLuint id;
        glGenTextures(1, &id);
        bind(4, id);
        glTexStorage2D(GL_TEXTURE_2D, 1, GL_DEPTH_COMPONENT24, n, n);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        return id;
    }
    void replay(const J& ops) {
        auto dest = savePath.parent_path() / "haeon-report.json";
        J output = J::list();
        try {
            for (auto& op : ops.items()) {
                auto k = op.str("op");
                if (k == "step") {
                    Input keys{op.at("move")[0].f(), op.at("move")[1].f(), op.yes("sprint"), op.yes("jump"),
                               op.yes("use")};
                    for (auto& key : op.at("buttons").items())
                        keys.buttons.push_back(key.text());
                    w->look(op.at("look"));
                    for (int i = 0; i < op.integer("frames", 1) && !w->won; i++) {
                        w->tick(keys);
                        keys.buttons.clear();
                    }
                } else if (k == "geometry") {
                    w->pump(true);
                    scene->blockGeometry = op.yes("wait", true);
                    scene->collect(*w, 16.f / 9, false, 720);
                    scene->blockGeometry = false;
                    output.push(scene->virtualStats);
                } else if (k == "pose")
                    output.push(scene->skeleton(*w, op.str("id")));
                else if (k == "stream") {
                    w->pump(op.yes("wait", true));
                    output.push(w->streamInfo());
                } else if (k == "audit")
                    output.push(scene->audit(*w));
                else if (k == "assert")
                    verify(op.at("check"), w->status());
                else if (k == "state" || k == "inspect" || k == "contacts" || k == "ray" || k == "sweep" ||
                         k == "path")
                    output.push(w->query(op));
                else
                    w->action(op);
            }
            writeJson(dest, J{{"ok", true}, {"results", output}, {"snapshot", w->snapshot()}});
        } catch (const std::exception& e) {
            writeJson(dest, J{{"ok", false}, {"error", e.what()}, {"results", output}});
            throw;
        }
    }
    void initialize() {
        auto& d = w->settings();
        for (auto& [key, _] : w->data.at("bindings").fields())
            keys += key;
        program = glCreateProgram();
        for (int type : {GL_VERTEX_SHADER, GL_FRAGMENT_SHADER}) {
            string code = bytesOf(w->folder / (type == GL_VERTEX_SHADER ? "scene.vert" : "scene.frag"));
            GLuint shader = glCreateShader(type);
            auto ptr = code.c_str();
            glShaderSource(shader, 1, &ptr, nullptr);
            glCompileShader(shader);
            GLint ok = 0;
            glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
            if (!ok) {
                char log[2048]{};
                glGetShaderInfoLog(shader, sizeof(log), nullptr, log);
                throw std::runtime_error(log);
            }
            glAttachShader(program, shader);
            glDeleteShader(shader);
        }
        glLinkProgram(program);
        GLint ok = 0;
        glGetProgramiv(program, GL_LINK_STATUS, &ok);
        require(ok, "Shader link failed");
        glUseProgram(program);
        glGenBuffers(1, &instances);
        depth = depthTexture(dim);
        empty = depthTexture(1);
        glGenFramebuffers(1, &fb);
        glBindFramebuffer(GL_FRAMEBUFFER, fb);
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, depth, 0);
        GLenum none = GL_NONE;
        glDrawBuffers(1, &none);
        glReadBuffer(GL_NONE);
        require(glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE,
                "Invalid depth framebuffer");
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        uint32_t white = 0xffffffffu;
        glGenTextures(1, &textures[""]);
        bind(0, textures[""]);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 1, 1, 0, GL_RGBA, GL_UNSIGNED_BYTE, &white);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
        for (auto& [name, rec] : w->data.at("mobileTextures").fields()) {
            auto file = rec.str("path");
            require(file.starts_with("textures/") && file.find("..") == string::npos, "Bad texture path");
            auto data = bytesOf(w->folder / path(file));
            int x = rec.integer("width"), y = rec.integer("height");
            require(x > 0 && y > 0 && size_t(x) * y * 4 == data.size(), "Invalid map");
            glGenTextures(1, &textures[name]);
            bind(0, textures[name]);
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, x, y, 0, GL_RGBA, GL_UNSIGNED_BYTE, data.data());
            glGenerateMipmap(GL_TEXTURE_2D);
        }
        for (int j = 0; j < 3; j++)
            bind(j, textures[""]);
        bind(3, textures.at(d.str("environment")));
        bind(4, empty);
        i("albedo", 0);
        i("normals", 1);
        i("orm", 2);
        i("environmentMap", 3);
        i("shadows", 4);
        V sun = vec(d.at("sun"), {.42f, .3f, -1}).unit();
        V ax = cross(fabsf(sun.y) > .99f ? right : up, sun).unit(), ay = cross(sun, ax);
        float rotation[9] = {ax.x, ay.x, sun.x, ax.y, ay.y, sun.y, ax.z, ay.z, sun.z};
        glUniformMatrix3fv(loc("lightSpace"), 1, GL_FALSE, rotation);
        v("sun", sun);
        v("sunlight", color(d.str("sunlight", "#ffdfae")));
        v("ambient", color(d.str("ambient", "#b8d2ec")) * d.num("fill", .79f));
        v("mist", color(d.str("mist", "#92b2c9")));
        v("horizon", color(d.str("horizon", "#ffc88f")));
        v("zenith", color(d.str("zenith", "#1e628c")));
        f("energy", d.num("energy", 2));
        f("fog", d.num("fog", .008f));
        f("exposure", d.num("exposure", 1));
        f("envPower", d.has("environment") ? d.num("ibl", 1) : 0);
    }
    void render(int width, int height) {
        GLint framebuffer;
        glGetIntegerv(GL_FRAMEBUFFER_BINDING, &framebuffer);
        if (w->data.has("plane")) {
            auto& p = w->data.at("plane");
            int unit = p.integer("ppu");
            int fw = int(p.at("size")[0].f()) * unit, fh = int(p.at("size")[1].f()) * unit;
            auto pixels = w->draw2(fw, fh);
            glUseProgram(program);
            bind(0, textures.at(""));
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, fw, fh, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());
            float scale = std::min(float(width) / fw, float(height) / fh);
            int dw = int(fw * scale), dh = int(fh * scale);
            glViewport((width - dw) / 2, (height - dh) / 2, dw, dh);
            glClear(GL_COLOR_BUFFER_BIT);
            glDisable(GL_DEPTH_TEST);
            i("pass", 4);
            glDrawArrays(GL_TRIANGLES, 0, 3);
            require(glGetError() == GL_NO_ERROR, "Sprite frame failed");
            return;
        }
        float aspect = float(width) / height;
        auto cam = w->camera();
        auto& s = *scene;
        s.collect(*w, aspect, false, height);
        glUseProgram(program);
        v("eye", cam.eye);
        v("forward", cam.forward);
        v("right", cam.horizontal);
        v("up", cam.vertical);
        v("lightCenter", cam.eye + cam.forward * 18);
        float tanY = tanf(cam.fov * rad * .5f);
        if (w->data.has("circuit")) {
            bool preview = w->state.str("phase") == "ready" || w->won;
            tanY *= std::clamp((preview ? 1.71f : .97f) / aspect, 1.f, preview ? 3.6f : 1.85f);
        }
        glUniform2f(loc("tangent"), tanY * aspect, tanY);
        f("farClip", cam.farPlane);
        f("seconds", w->frame / 60.f);
        int count = std::min(8, int(s.lights.size()));
        i("lights", count);
        for (int j = 0; j < count; j++) {
            auto& l = s.lights[j];
            auto suffix = "[" + std::to_string(j) + "]";
            glUniform4f(loc("bulbs" + suffix), l.pos.x, l.pos.y, l.pos.z, l.range);
            glUniform4f(loc("cones" + suffix), l.dir.x, l.dir.y, l.dir.z, l.cosAngle);
            v("colors" + suffix, l.tint);
        }
        for (size_t j = s.meshes.size(); j < buffers.size(); j++) {
            glDeleteBuffers(1, &buffers[j].vertex);
            glDeleteBuffers(1, &buffers[j].index);
        }
        buffers.resize(s.meshes.size());
        for (size_t j = 0; j < s.meshes.size(); j++) {
            auto& b = buffers[j];
            auto& m = s.meshes[j];
            if (b.version == m.version && !s.deformed.contains(int(j))) continue;
            if (!m.version) {
                glDeleteBuffers(1, &b.vertex);
                glDeleteBuffers(1, &b.index);
                b = {};
                continue;
            }
            if (!b.vertex) {
                glGenBuffers(1, &b.vertex);
                glGenBuffers(1, &b.index);
            }
            if (b.version != m.version) {
                glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, b.index);
                glBufferData(GL_ELEMENT_ARRAY_BUFFER, GLsizeiptr(m.indices.size() * 4), m.indices.data(),
                             GL_STATIC_DRAW);
            }
            b.version = m.version;
            glBindBuffer(GL_ARRAY_BUFFER, b.vertex);
            auto& vertices = s.deformed.contains(int(j)) ? s.deformed.at(int(j)) : m.vertices;
            glBufferData(GL_ARRAY_BUFFER, GLsizeiptr(vertices.size() * sizeof(Vertex)), vertices.data(),
                         GL_STATIC_DRAW);
        }
        auto attrib = [](int idx, int size, int stride, int offset, int rate) {
            glEnableVertexAttribArray(idx);
            glVertexAttribPointer(idx, size, GL_FLOAT, GL_FALSE, stride,
                                  reinterpret_cast<const void*>(intptr_t(offset)));
            glVertexAttribDivisor(idx, rate);
        };
        bool shadows = w->settings().yes("shadows", true);
        auto& tc = w->settings().at("toon");
        glUniform2f(loc("pixelStep"), 1.f / width, 1.f / height);
        glUniform4f(loc("toon"), tc.num("edge", .12f), tc.num("softness", .055f), tc.num("highlight", .23f),
                    tc.num("mix", .94f));
        auto tint = [&](const char* key, V col, float val) { glUniform4f(loc(key), col.x, col.y, col.z, val); };
        tint("shadeTint", color(tc.str("shade", "#938bc4")), tc.num("bounce", .14f));
        tint("inkColor", color(tc.str("ink", "#251d37")), tc.num("outline", 1.3f));
        tint("rimTint", color(tc.str("rimColor", "#ffe0b0")), tc.num("rim", .42f));
        bool hasInk = false;
        auto batches = [&](bool onlyShadow, bool outline = false) {
            i("pass", onlyShadow ? 1 : outline ? 3 : 0);
            for (auto& draw : s.draws) {
                if (onlyShadow && !draw.shadow) continue;
                auto& m = s.materials.at(draw.material);
                if (outline && m.style != 5) continue;
                if (m.style == 5) hasInk = true;
                auto& b = buffers.at(draw.mesh);
                i("style", m.style);
                f("accent", m.accent);
                if (!onlyShadow) {
                    v("base", m.base);
                    f("metal", m.metal);
                    f("rough", m.roughness);
                    f("emission", m.emission);
                    f("repeatUV", m.scale);
                    f("opacity", m.opacity);
                    bind(0, textures.at(m.albedo));
                    bind(1, textures.at(m.normal));
                    bind(2, textures.at(m.orm));
                    glUniform4f(loc("maps"), !m.albedo.empty(), !m.normal.empty(), !m.orm.empty(), shadows);
                }
                glBindBuffer(GL_ARRAY_BUFFER, b.vertex);
                attrib(0, 3, 32, 0, 0);
                attrib(1, 3, 32, 12, 0);
                attrib(2, 2, 32, 24, 0);
                glBindBuffer(GL_ARRAY_BUFFER, instances);
                glBufferData(GL_ARRAY_BUFFER, GLsizeiptr(draw.transforms.size() * sizeof(M)),
                             draw.transforms.data(), GL_STREAM_DRAW);
                for (int j = 0; j < 4; j++)
                    attrib(3 + j, 3, 48, j * 12, 1);
                glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, b.index);
                glDrawElementsInstanced(GL_TRIANGLES, GLsizei(s.meshes[draw.mesh].indices.size()),
                                        GL_UNSIGNED_INT, nullptr, GLsizei(draw.transforms.size()));
            }
        };
        glEnable(GL_DEPTH_TEST);
        if (shadows) {
            bind(4, empty);
            glBindFramebuffer(GL_FRAMEBUFFER, fb);
            glViewport(0, 0, dim, dim);
            glClear(GL_DEPTH_BUFFER_BIT);
            batches(true);
        }
        bind(4, depth);
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glViewport(0, 0, width, height);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        for (int k = 0; k < 7; k++)
            glDisableVertexAttribArray(k);
        glDisable(GL_DEPTH_TEST);
        i("pass", 2);
        glDrawArrays(GL_TRIANGLES, 0, 3);
        glEnable(GL_DEPTH_TEST);
        batches(false);
        if (hasInk && tc.num("outline", 1.3f) > 0) batches(false, true);
        require(glGetError() == GL_NO_ERROR, "GLES frame failed");
    }
};
std::unique_ptr<Player> active;
} // namespace
void boot(const string& root, const string& save) {
    auto p = std::make_unique<Player>();
    p->savePath = path(save);
    auto script = path(root) / "startup.json";
    auto project = readJson(path(root) / "game.json");
    p->online = project.has("endpoint");
    J state;
    try {
        if (!p->online && !fs::exists(script) && fs::exists(p->savePath)) state = readJson(p->savePath);
    } catch (...) {
    }
    if (state.str("revision") != project.str("revision")) state = J{};
    p->w = std::make_unique<World>(std::move(project), path(root), state);
    p->scene = std::make_unique<Scene>(*p->w);
    if (p->online) p->scene->prepareAvatars();
    p->initialize();
    if (fs::exists(script)) p->replay(readJson(script));
    active = std::move(p);
}
string frame(int width, int height, double seconds, float side, float forward, float pitchDelta, float yawDelta,
             int buttons) {
    require(active && width > 0 && height > 0, "Renderer not initialized");
    auto& p = *active;
    if (!p.online && (buttons & 4)) {
        p.w = std::make_unique<World>(p.w->data, p.w->folder);
        p.scene = std::make_unique<Scene>(*p.w);
        for (auto& b : p.buffers) {
            glDeleteBuffers(1, &b.vertex);
            glDeleteBuffers(1, &b.index);
        }
        p.buffers.clear();
        p.lag = 0;
        p.pending = 0;
    }
    auto& w = *p.w;
    p.pending |= buttons;
    w.look(A{w.pitch + pitchDelta, w.yaw + yawDelta});
    p.lag += std::clamp(seconds, .0, .12);
    while (p.online || p.lag >= 1. / 60) {
        Input input{side, forward, side * side + forward * forward > .8f, bool(p.pending & 1),
                    bool(p.pending & 2)};
        for (int i = 0; i < int(p.keys.size()); i++)
            if (p.pending & (8 << i)) input.buttons.push_back(p.keys.substr(i, 1));
        p.pending = 0;
        if (p.online) {
            p.client.sample(input);
            p.lag = 0;
            break;
        }
        w.tick(input);
        p.lag -= 1. / 60;
    }
    p.render(width, height);
    string prefix;
    if (p.online) {
        if (w.local.empty()) return "Connecting...";
        prefix = (p.client.zone < 0 ? string("ONLINE") : ("WORLD " + std::to_string(p.client.zone + 1))) +
                 "  /  " + std::to_string(w.remote.fields().size()) + "     ";
    }
    if (w.data.has("circuit")) {
        auto& s = w.state;
        auto time = [](int ticks) {
            return std::to_string(ticks / 3600) + ":" + std::to_string(100 + ticks / 60 % 60).substr(1) + "." +
                   std::to_string(100 + (ticks % 60) * 100 / 60).substr(1);
        };
        if (w.won)
            return "FINISH     " + time(s.integer("elapsed")) + "     BEST     " + time(s.integer("best"));
        if (s.str("phase") == "ready")
            return "NARAE HORIZON    /    LEFT: STEER     RIGHT: GAS    /    DRAG DOWN: BRAKE     G: DEMO";
        if (s.str("phase") == "count")
            return "COSTA VELA     /     " + std::to_string((s.integer("count") + 49) / 50);
        string suffix = s.yes("wrong")                                ? "   WRONG WAY"
                        : s.integer("speed") > s.integer("guide") + 6 ? "   BRAKE"
                                                                      : "";
        return (s.yes("auto") ? string("DEMO   ") : string("")) + "LAP " + std::to_string(s.integer("lap")) +
               "/" + std::to_string(w.data.at("circuit").integer("laps")) + "    " +
               time(s.integer("current")) + "     " + std::to_string(s.integer("speed")) + " KM/H    " +
               (s.integer("gear") < 0 ? "R" : std::to_string(s.integer("gear"))) +
               "   N " + std::to_string(s.integer("nitro")) + "   " +
               (s.integer("boost") ? "BOOST" : std::to_string(int(100*s.num("charge")))+"%") + suffix;
    }
    if (w.won && w.data.has("gallery"))
        return prefix + "COMPLETE   /   " + std::to_string(w.state.integer("score")) + " PTS";
    if (w.won) return prefix + w.data.at("hud").str("ending", "Complete");
    if (!w.caption().empty()) return prefix + w.caption();
    return prefix + (w.prompt.empty() ? w.objective : w.prompt);
}
string endpoint() {
    return active->w->data.str("endpoint");
}
string upload() {
    return active->client.request(*active->w);
}
void receive(const string& raw) {
    auto& p = *active;
    auto& w = *p.w;
    p.client.receive(w, raw);
    int count = int(w.remote.fields().size());
    if (!w.data.yes("qaReport")) return;
    auto current = std::to_string(p.client.zone) + w.state.dump();
    if (p.reported != count || p.reportedState != current || p.client.seq % 30 == 0) {
        p.reportedState = std::move(current);
        writeJson(p.savePath.parent_path() / "haeon-report.json", J{{"ok", true},
                                                                    {"snapshot", w.snapshot()},
                                                                    {"players", count},
                                                                    {"zone", p.client.zone},
                                                                    {"ack", p.client.seq}});
        p.reported = count;
    }
}
void save() {
    if (active && !active->online) writeJson(active->savePath, active->w->snapshot());
}
string bindings() {
    if (!active) return "";
    return active->w->data.has("circuit") ? "#" + active->keys : active->keys;
}
string audio() {
    if (!active) return "[]";
    auto& w = *active->w;
    J list = J::list();
    for (auto& s : w.sounds)
        list.push(
            J{{"file", w.data.at("assets").str(s.asset)}, {"loop", s.loop}, {"db", s.db}, {"id", s.asset}});
    if (w.data.has("circuit")) {
        auto& s = w.state;
        float mix = w.won ? .075f : 1.f;
        list.push(J{{"pitch", std::clamp(s.num("rpm", 950) / 3000.f, .32f, 2.9f)},
                    {"motor", mix * (.48f + .52f * sat(s.num("load")))},
                    {"skid", mix * s.num("scrub")},
                    {"air", mix * sat(s.num("speed") / 172)}});
    }
    w.sounds.clear();
    return list.dump();
}
} // namespace hn::mobile
