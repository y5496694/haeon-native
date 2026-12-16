#pragma once
// Pixel-art renderer. World coordinates are tile units with +Y up.
// Map row zero is the top. Actor anchors are bottom centre.
namespace hn {
namespace flat {
inline V xy(const J& a, V def = {}) {
    return a.size() < 2 ? def : V{a[0].f(), a[1].f(), 0};
}
inline uint32_t color(const string& s) {
    unsigned n = unsigned(std::stoul(s.substr(1), nullptr, 16));
    if (s.size() == 7) n = (n << 8) | 255;
    return n >> 24 | ((n >> 8) & 0xff00) | ((n & 0xff00) << 8) | (n << 24);
}
inline uint32_t mix8(uint32_t a, uint32_t b, unsigned f) {
    auto blend = [&](int i) { return (((a >> i & 255) * (255 - f) + (b >> i & 255) * f + 127) / 255) << i; };
    return 0xff000000u | blend(0) | blend(8) | blend(16);
}
inline V anchor(const J& def, const J& override2, int frame) {
    V base = xy(override2.at("at"), xy(def.at("at")));
    return base + xy(def.at("shift")) * sinf(tau * frame / def.num("period", 120));
}
inline string key(int x, int y) {
    return std::to_string(x) + "," + std::to_string(y);
}
inline string glyph(const World& w, int x, int row) {
    auto& m = w.layer2.at("tiles");
    if (m.size()) {
        auto& a = m.at(key(x, row));
        if (!a.null()) return a.text();
    }
    return string(1, w.tiles2.at(row).at(x));
}
} // namespace flat
void World::start2() {
    auto& p = data.at("plane");
    std::map<char, uint32_t> palette = {{'.', 0}};
    for (auto& [key, value] : p.at("palette").fields())
        palette[key[0]] = flat::color(value.text());
    for (auto& row : p.at("map").items())
        tiles2.push_back(row.text());
    for (auto& [name, def] : p.at("sprites").fields()) {
        auto& sprite = sprites2[name];
        sprite.ticks = def.integer("ticks", 8);
        bool rgba = def.has("pixels");
        for (auto& fr : def.at(rgba ? "pixels" : "frames").items()) {
            sprite.height = int(fr.size());
            sprite.width = int(fr[0].text().size()) / (rgba ? 8 : 1);
            auto& pixels = sprite.frames.emplace_back();
            for (auto& row : fr.items()) {
                auto s = row.text();
                if (rgba) {
                    for (size_t j = 0; j < s.size(); j += 8)
                        pixels.push_back(flat::color("#" + s.substr(j, 8)));
                } else
                    for (char c : s)
                        pixels.push_back(palette.at(c));
            }
        }
    }
}
void World::edit2(const J& op) {
    auto& p = data.at("plane");
    require(p.object(), "No plane");
    if (op.str("op") == "actor2d") {
        auto id = op.str("actor");
        require(p.at("actors").has(id) && (!op.has("sprite") || sprites2.contains(op.str("sprite"))),
                "Invalid 2D actor or sprite");
        for (auto key : {"visible", "at", "sprite"})
            if (op.has(key)) layer2["actors"][id][key] = op.at(key);
    } else {
        int x = op.integer("col"), row = op.integer("row");
        auto tile = op.str("tile");
        require(x >= 0 && row >= 0 && row < int(tiles2.size()) && x < int(tiles2.front().size()) &&
                    (tile == "." || p.at("tiles").has(tile)),
                "Invalid tile edit");
        layer2["tiles"][flat::key(x, row)] = tile;
    }
}
void World::move2(const Input& in) {
    auto& p = data.at("plane");
    bool platform = p.str("mode") == "platform", ground = player.grounded;
    auto& pos = player.feet;
    auto& vel = player.velocity;
    V body = flat::xy(p.at("body"), {.7f, 1, 0});
    int rows = int(tiles2.size()), cols = int(tiles2.front().size());
    V dir = {in.side, platform ? 0 : in.forward, 0};
    if (dir.sq() > 1) dir = dir.unit();
    float speed = settings().num("speed", 5) * (in.sprint ? settings().num("sprint", 1.5f) : 1);
    vel.x = dir.x * speed;
    if (vel.x != 0) layer2["flip"] = vel.x < 0;
    if (platform) {
        if (in.jump && ground) {
            vel.y = settings().num("jump", 9);
            trigger("jump");
        }
        vel.y = std::max(-32.f, vel.y - physics.gravity / 60);
    } else
        vel.y = dir.y * speed;
    player.grounded = false;
    auto overlaps = [&](V q, V size) {
        return fabsf(pos.x - q.x) < (body.x + size.x) * .5f - .0001f && pos.y < q.y + size.y - .0001f &&
               pos.y + body.y > q.y + .0001f;
    };
    bool danger = false;
    int steps = std::clamp(int(vel.len() / 12) + 1, 1, 32);
    for (int n = 0; n < steps; n++)
        for (int axis = 0; axis < 2; axis++) {
            float old = pos[axis];
            float delta = vel[axis] / (60 * steps);
            pos[axis] += delta;
            auto resolve = [&](V q, V size, bool ledge) {
                if (!overlaps(q, size)) return;
                if (ledge && (axis == 0 || delta >= 0 || old < q.y + size.y - .001f)) return;
                if (axis == 0)
                    pos.x = q.x + (delta > 0 ? -1 : 1) * (body.x + size.x) * .5f;
                else if (delta > 0)
                    pos.y = q.y - body.y;
                else {
                    pos.y = q.y + size.y;
                    player.grounded = true;
                }
                vel[axis] = 0;
            };
            for (int y = std::max(0, int(floorf(pos.y))); y < std::min(rows, int(ceilf(pos.y + body.y))); y++)
                for (int x = std::max(0, int(floorf(pos.x - body.x * .5f)));
                     x < std::min(cols, int(ceilf(pos.x + body.x * .5f))); x++) {
                    auto kind = p.at("tiles").at(flat::glyph(*this, x, rows - 1 - y)).str("kind");
                    V q = {x + .5f, float(y), 0};
                    if (kind == "hazard" && overlaps(q, one)) danger = true;
                    if (kind == "solid" || kind == "platform") resolve(q, one, kind == "platform");
                }
            for (auto& [id, a] : p.at("actors").fields()) {
                auto& o = layer2.at("actors").at(id);
                if (a.yes("solid") && o.yes("visible", true))
                    resolve(flat::anchor(a, o, frame), flat::xy(a.at("size")), false);
            }
            pos.x = std::clamp(pos.x, body.x * .5f, std::max(body.x * .5f, cols - body.x * .5f));
            if (!platform) pos.y = std::clamp(pos.y, 0.f, std::max(0.f, rows - body.y));
        }
    if (danger || pos.y < -3) {
        pos = spawn;
        vel = {};
        player.grounded = false;
        trigger("respawn");
        return;
    }
    if (platform && player.grounded && !ground) trigger("land");
    prompt.clear();
    for (auto& [id, a] : p.at("actors").fields()) {
        if (!a.has("event")) continue;
        auto k = "flat_" + id;
        auto& o = layer2.at("actors").at(id);
        if (o.yes("visible", true) && overlaps(flat::anchor(a, o, frame), flat::xy(a.at("size")))) {
            if (a.yes("use")) prompt = "E";
            if (a.yes("use") ? in.use : !inside.has(k)) {
                if (a.yes("once")) layer2["actors"][id]["visible"] = false;
                trigger(a.str("event"));
            }
            inside[k] = true;
        } else
            inside.erase(k);
    }
}
vector<uint32_t> World::draw2(int width, int height, bool bgra) const {
    auto& p = data.at("plane");
    V extent = flat::xy(p.at("size"));
    int unit = p.integer("ppu"), w = int(extent.x) * unit, h = int(extent.y) * unit;
    int rows = int(tiles2.size()), cols = int(tiles2.front().size());
    V origin = {};
    if (!p.yes("fixed")) {
        origin.x = std::clamp(player.feet.x - extent.x * .5f, 0.f, std::max(0.f, cols - extent.x));
        origin.y = std::clamp(player.feet.y - extent.y * .43f, 0.f, std::max(0.f, rows - extent.y));
    }
    vector<uint32_t> buf(w * h);
    auto sky = flat::color(p.str("sky", "#245485")), base = flat::color(p.str("horizon", "#FFBD83"));
    for (int i = 0; i < h; i++)
        std::fill_n(buf.begin() + i * w, w, flat::mix8(sky, base, 255 * i / h));
    auto paint = [&](string id, V q, V size, bool flip = false) {
        auto& s = sprites2.at(id);
        auto& pixels = s.frames[(frame / s.ticks) % s.frames.size()];
        int sx = int(roundf((q.x - size.x * .5f) * unit)), sy = h - int(roundf((q.y + size.y) * unit));
        int sw = std::max(1, int(roundf(size.x * unit))), sh = std::max(1, int(roundf(size.y * unit)));
        for (int y = std::max(0, sy); y < std::min(h, sy + sh); y++) {
            int r = (y - sy) * s.height / sh;
            for (int x = std::max(0, sx); x < std::min(w, sx + sw); x++) {
                int c = (x - sx) * s.width / sw;
                auto pixel = pixels[r * s.width + (flip ? s.width - 1 - c : c)];
                auto& dest = buf[y * w + x];
                if (pixel >> 24) dest = pixel >> 24 == 255 ? pixel : flat::mix8(dest, pixel, pixel >> 24);
            }
        }
    };
    std::multimap<int, string> order;
    for (auto& [id, a] : p.at("actors").fields())
        order.emplace(a.integer("layer"), id);
    auto actors = [&](int group) {
        for (auto& [z, id] : order) {
            if ((z < 0 ? -1 : z > 0 ? 1 : 0) != group) continue;
            auto& a = p.at("actors").at(id);
            auto& o = layer2.at("actors").at(id);
            if (!o.yes("visible", true)) continue;
            V size = flat::xy(a.at("size"));
            V q = flat::anchor(a, o, frame) - origin * a.num("parallax", 1);
            auto sprite = o.str("sprite", a.str("sprite"));
            if (a.yes("repeat")) {
                q.x = fmodf(q.x, size.x) - size.x;
                for (; q.x < extent.x + size.x; q.x += size.x)
                    paint(sprite, q, size);
            } else
                paint(sprite, q, size);
        }
    };
    actors(-1);
    for (int y = int(origin.y); y < std::min(rows, int(origin.y + extent.y) + 1); y++)
        for (int x = int(origin.x); x < std::min(cols, int(origin.x + extent.x) + 1); x++) {
            auto tile = flat::glyph(*this, x, rows - y - 1);
            if (tile != ".") paint(p.at("tiles").at(tile).str("sprite"), V{x + .5f, float(y), 0} - origin, one);
        }
    actors(0);
    V body = flat::xy(p.at("body"), {.7f, 1, 0});
    string hero = p.str("hero");
    auto id = p.str(p.str("mode") == "platform" && !player.grounded ? "air"
                    : player.velocity.sq() > .01f                   ? "walk"
                                                                    : "hero",
                    hero);
    for (auto& [key, peer] : remote.fields())
        if (key != local) paint(hero, vec(peer.at("at")) - origin, body);
    paint(id, player.feet - origin, body, layer2.yes("flip"));
    actors(1);
    if (!bgra && width == w && height == h) return buf;
    vector<uint32_t> output(width * height, 0xff080a12u);
    float scale = std::min(float(width) / w, float(height) / h);
    int dw = int(w * scale), dh = int(h * scale);
    for (int y = 0; y < dh; ++y)
        for (int x = 0; x < dw; ++x) {
            uint32_t c = buf[(y * h / dh) * w + x * w / dw];
            if (bgra) c = (c & 0xff00ff00u) | ((c & 255) << 16) | ((c >> 16) & 255);
            output[(y + (height - dh) / 2) * width + x + (width - dw) / 2] = c;
        }
    return output;
}
} // namespace hn
