#include "geometry.hpp"
#include <tuple>
namespace hn {
void Mesh::finish() {
    require(!vertices.empty() && !indices.empty(), "Empty mesh");
    V lo = vertices[0].p, hi = lo;
    for (auto& v : vertices)
        for (int i = 0; i < 3; i++) {
            lo[i] = std::min(lo[i], v.p[i]);
            hi[i] = std::max(hi[i], v.p[i]);
        }
    center = (lo + hi) * .5f;
    for (auto& v : vertices)
        radius = std::max(radius, (v.p - center).len());
}
int Scene::addMesh(Mesh m) {
    m.finish();
    m.version = ++generation;
    if (!unused.empty()) {
        int k = unused.back();
        unused.pop_back();
        meshes[k] = std::move(m);
        return k;
    }
    meshes.push_back(std::move(m));
    return int(meshes.size()) - 1;
}
namespace {
void grid(Mesh& m, int nx, int ny, auto vertex) {
    for (int j = 0; j <= ny; j++)
        for (int i = 0; i <= nx; i++) {
            uint32_t a = uint32_t(m.vertices.size()), b = a + nx + 1;
            m.vertices.push_back(vertex(float(i) / nx, float(j) / ny));
            if (i < nx && j < ny) m.indices.insert(m.indices.end(), {a, b, a + 1, a + 1, b, b + 1});
        }
}
Mesh geometry(const J& d) {
    Mesh m;
    auto k = d.str("kind");
    V s = vec(d.at("size"), one);
    int n = std::clamp(d.integer("sides", 24), 3, 256);
    if (k == "box") {
        for (auto normal : {right, -right, up, -up, front, -front}) {
            V u = cross(normal, fabsf(normal.y) > .9f ? front : up);
            V v = cross(u, normal);
            grid(m, 1, 1, [&](float x, float y) {
                return Vertex{(normal * .5f + u * (x - .5f) + v * (y - .5f)) * s, normal, x, y};
            });
        }
    } else if (k == "ball") {
        grid(m, n, std::max(4, n / 2), [&](float u, float v) {
            float a = u * tau, b = (v - .5f) * pi;
            V q{cosf(a) * cosf(b), sinf(b), sinf(a) * cosf(b)};
            return Vertex{q * s * .5f, V{q.x / s.x, q.y / s.y, q.z / s.z}.unit(), u, v};
        });
    } else if (k == "column") {
        float tip = d.num("tip", 1);
        for (int j = 0; j < n; j++) {
            float a = tau * j / n, b = tau * (j + 1) / n;
            V start{cosf(a), 0, sinf(a)}, end{cosf(b), 0, sinf(b)};
            V norm = ((start + end).unit() + up * ((1 - tip) * s.x * .5f / s.y)).unit();
            grid(m, 1, 1, [&](float u, float v) {
                V dir = mix(start, end, u);
                return Vertex{(dir * (.5f * std::lerp(1.f, tip, v)) + up * (v - .5f)) * s,
                              n <= 10 ? norm : (dir + up * ((1 - tip) * s.x * .5f / s.y)).unit(), (j + u) / n,
                              v};
            });
            for (int side : {-1, 1}) {
                if (side == 1 && tip == 0) continue;
                uint32_t i = uint32_t(m.vertices.size());
                for (auto dir : {V{}, start, end}) {
                    auto p = dir * (side > 0 ? tip : 1) * .5f;
                    m.vertices.push_back({(p + up * (side * .5f)) * s, up * float(side), p.x + .5f, p.z + .5f});
                }
                m.indices.insert(m.indices.end(), {i, i + 1, i + 2});
            }
        }
    } else if (k == "ring") {
        grid(m, n, 12, [&](float u, float v) {
            float a = u * tau, b = v * tau;
            V r{cosf(a), 0, sinf(a)}, normal = r * cosf(b) + up * sinf(b);
            return Vertex{r * ((s.x - s.y) * .5f) + normal * (s.y * .5f), normal, u, v};
        });
    } else if (k == "fir") {
        // Phyllotactic branch whorls with irregular, folded sprays.
        Rng rng{7528};
        auto tri = [&](V a, V b, V c, V n, float v) {
            auto idx = uint32_t(m.vertices.size());
            m.vertices.push_back({a, n, 0, 0});
            m.vertices.push_back({b, n, 1, v});
            m.vertices.push_back({c, n, .5f, v});
            m.indices.insert(m.indices.end(), {idx, idx + 1, idx + 2});
        };
        for (int i = 0; i < 7; i++) {
            float a = tau * i / 7, b = tau * (i + 1) / 7;
            V trunk{cosf(a), 0, sinf(a)};
            tri(trunk * .15f - up * .3f, V{cosf(b), 0, sinf(b)} * .15f - up * .3f, up * 9, trunk, 0);
        }
        for (int j = 0; j < (d.yes("coarse") ? 24 : 105); j++) {
            float t = j / (d.yes("coarse") ? 24.f : 105.f), a = j * 2.399963f + rng.unit() * .32f;
            float r = (.17f + 1.87f * powf(1 - t, .69f)) * rng.range(.52f, 1.08f);
            V axis{cosf(a), 0, sinf(a)}, side = cross(axis, up);
            V start = up * (1.5f + 8 * t + rng.unit() * .23f), end = start + axis * r - up * (r * .34f - .16f);
            for (float sign : {-1.f, 1.f}) {
                V wing = side * sign * (.11f + .27f * r),
                  norm = (axis * .75f + up * .55f + side * sign * .5f).unit();
                V mid = mix(start, end, .47f) + wing - up * .27f;
                tri(start, mid, end, norm, 1);
                for (int branch = 0; branch < (d.yes("coarse") ? 0 : 3); branch++) {
                    V p = mix(start, end, .24f + .205f * branch);
                    tri(p, p + wing * (1.25f - .21f * branch) + axis * (.29f * r) - up * rng.range(.16f, .53f),
                        p + axis * (.35f * r), norm, 1);
                }
            }
        }
    } else if (k == "grass") {
        Rng rng{514};
        for (int i = 0; i < 10; i++) {
            float a = rng.unit() * tau;
            V axis{cosf(a), 0, sinf(a)}, p = axis * rng.range(.05f, .42f),
                                         r = cross(axis, up) * rng.range(.022f, .068f);
            V normal = (up + axis * .7f).unit();
            uint32_t first = uint32_t(m.vertices.size());
            m.vertices.push_back({p - r, normal, 0, 0});
            m.vertices.push_back({p + r, normal, 1, 0});
            m.vertices.push_back({p + axis * .32f + up * rng.range(.45f, 1), up, .5f, 1});
            m.indices.insert(m.indices.end(), {first, first + 1, first + 2});
        }
    } else if (k == "water" || k == "terrain") {
        int res = std::clamp(d.integer("resolution", k == "water" ? 100 : 48), 2, 512);
        std::optional<HeightField> terrain;
        if (k == "terrain") terrain.emplace(d);
        grid(m, res, res, [&](float u, float v) {
            V p = {(u - .5f) * s.x, 0, (v - .5f) * s.z}, nrm = up;
            if (terrain) terrain->sample(p, p.y, nrm);
            return Vertex{p, nrm, u, v};
        });
    } else
        throw std::runtime_error("No geometry for " + k);
    return m;
}
} // namespace
int Scene::makeMesh(const J& spec) {
    J key = J::obj();
    for (auto k :
         {"kind", "size", "sides", "tip", "seed", "resolution", "frequency", "island", "origin", "coarse"})
        if (spec.has(k)) key[k] = spec.at(k);
    auto code = key.dump();
    if (!meshIds.contains(code)) meshIds[code] = addMesh(geometry(key));
    return meshIds.at(code);
}
Scene::Scene(const World& w) {
    surfaces[""] = 0;
    materials.emplace_back();
    for (auto& [id, d] : w.data.at("materials").fields()) {
        Material m;
        m.base = color(d.str("color", "#aca699"));
        m.metal = d.num("metal");
        m.emission = d.num("glow");
        m.scale = d.num("scale", 1);
        m.roughness = d.num("roughness", .74f);
        auto kind = d.str("style");
        m.albedo = d.str("texture");
        m.normal = d.str("normal");
        m.orm = d.str("orm");
        if (d.str("color").size() == 9) m.opacity = std::stoi(d.str("color").substr(7), nullptr, 16) / 255.f;
        if (kind == "stone") {
            m.style = 1;
            m.accent = d.num("moss");
        }
        if (kind == "leaf") {
            m.style = 2;
            m.accent = d.num("wind", 1);
        }
        if (kind == "sea") {
            m.style = 3;
            m.accent = d.num("amplitude", .14f);
            m.shallow = color(d.str("shallow", "#32868d"));
        }
        if (kind == "toon" || (w.settings().at("toon").str("scope") == "all" && m.style == 0)) m.style = 5;
        if (d.yes("unlit")) m.style = 4;
        surfaces[id] = int(materials.size());
        materials.push_back(m);
    }
    building = &w;
    auto glbStart = materials.size();
    for (auto& [key, rel] : w.data.at("assets").fields())
        if (path(rel.text()).extension() == ".glb") models[key] = loadModel(w.asset(key), key);
    auto& toon = w.settings().at("toon");
    if (toon.object() && toon.str("scope") != "marked") {
        materials[0].style = 5;
        for (size_t i = glbStart; i < materials.size(); i++)
            materials[i].style = 5;
    }
    std::set<string> streamed;
    for (auto& [key, p] : w.pages)
        for (auto& [id, d] : p.values.fields())
            streamed.insert(id);
    for (auto& [id, e] : w.entities)
        if (!streamed.contains(id)) addPart(e, *e.spec, {});
    fixed = meshes.size();
    reconcile(w);
    audit(w);
}
void Scene::addPart(const Entity& e, const J& d, M local) {
    auto kind = d.str("kind");
    DrawPart part;
    part.local = local;
    part.definition = &d;
    part.shadow = d.yes("shadow", kind != "water" && kind != "particles");
    part.material = surfaces.at(d.str("mat"));
    part.nearRange = d.num("near");
    part.farRange = d.num("far");
    if (kind == "light" || kind == "spot") {
        part.mesh = -2;
    } else if (kind == "virtual") {
        part.hvg = d.str("asset");
        part.mesh = -3;
        openGeometry(part.hvg, building->asset(part.hvg));
    } else if (kind == "model") {
        part.model = d.str("asset");
        require(models.contains(part.model), "Unknown model asset");
        // Independently animated skeletons need independent output vertex streams.
        auto& model = models.at(part.model);
        for (size_t i = 0; i < model.nodes.size(); i++) {
            auto& node = model.nodes[i];
            if (node.mesh < 0) continue;
            for (auto prim : model.parts.at(node.mesh))
                if ((node.skin >= 0 && model.weights.contains(prim.mesh)) || model.shapes.contains(prim.mesh)) {
                    int copy = addMesh(meshes.at(prim.mesh));
                    part.skinMeshes[{int(i), prim.mesh}] = copy;
                }
        }
    } else if (kind == "batch") {
        part.mesh = makeMesh(d.at("mesh"));
        for (auto& row : d.at("instances").items()) {
            part.instances.push_back(M::pose(vec(row), Q::euler({row[3].f(), row[4].f(), row[5].f()}),
                                             {row[6].f(), row[7].f(), row[8].f()}));
        }
        if (part.instances.empty()) {
            Rng rng{unsigned(d.integer("seed", 1))};
            V area = vec(d.at("area"), {10, 0, 10});
            auto& scl = d.at("scales");
            const HeightField* field = nullptr;
            if (d.has("conform")) {
                auto& land = building->entities.at(d.str("conform"));
                field = building->physics.bodies.at(land.colliders.at(0)).terrain.get();
            }
            for (int i = 0; i < d.integer("count", 1); i++) {
                V p = rng.cube() * area;
                if (field) {
                    V normal;
                    field->sample(p, p.y, normal);
                }
                float yaw = rng.unit() * tau;
                float scale = rng.range(scl[0].f(.7f), scl[1].f(1.3f));
                part.instances.push_back(M::pose(p, Q::axis(up, yaw), one * scale));
            }
        }
    } else if (kind == "particles") {
        part.mesh =
            makeMesh(J{{"kind", "ball"}, {"sides", 5}, {"size", vec(d.at("size"), one * .048f).json()}});
    } else if (kind != "group" && kind != "marker" && kind != "sound")
        part.mesh = makeMesh(d);
    if (part.mesh != -1 || !part.model.empty()) parts[e.id].push_back(std::move(part));
    for (auto& child : d.at("parts").items()) {
        M transform = M::pose(vec(child.at("at")), Q::euler(vec(child.at("rot"))), vec(child.at("scale"), one));
        addPart(e, child, local * transform);
    }
}
J Scene::audit(const World& w) const {
    int unseen = 0;
    J assets = J::obj();
    for (auto& [key, v] : w.data.at("assets").fields()) {
        require(fs::is_regular_file(w.asset(key)), "Missing asset " + key);
        assets[key] = utf8(path(v.text()).extension());
    }
    for (auto& [id, e] : w.entities) {
        if (!e.loaded) unseen++;
        if (!e.clip.empty()) {
            auto& model = models.at(e.spec->str("asset"));
            require(model.clips.contains(e.clip), "Unknown animation " + e.clip);
        }
    }
    return J{{"assets", assets},
             {"meshes", meshes.size()},
             {"materials", surfaces.size() - 1},
             {"inactive", unseen}};
}
void Scene::reconcile(const World& w) {
    if (pageEpoch == w.pageEpoch) return;
    std::map<string, size_t> live;
    for (auto& [key, p] : w.pages)
        for (auto& [id, d] : p.values.fields())
            live[id] = p.serial;
    for (auto& [id, epoch] : tiles)
        if (!live.contains(id) || live.at(id) != epoch) {
            parts.erase(id);
            motion.erase(id);
        }
    std::set<int> active;
    if (avatar >= 0) active.insert(avatar);
    for (auto& [key, page] : resident)
        active.insert(page.mesh);
    for (auto& [id, list] : parts)
        for (auto& part : list) {
            active.insert(part.mesh);
            for (auto& [_, mesh] : part.skinMeshes)
                active.insert(mesh);
        }
    for (size_t i = fixed; i < meshes.size(); i++)
        if (meshes[i].version && !active.contains(int(i))) {
            meshes[i] = Mesh{};
            unused.push_back(int(i));
        }
    std::erase_if(meshIds, [&](const auto& kv) { return !meshes[kv.second].version; });
    for (auto& [id, epoch] : live)
        if (!tiles.contains(id) || tiles.at(id) != epoch) {
            auto& e = w.entities.at(id);
            addPart(e, *e.spec, {});
        }
    tiles = std::move(live);
    pageEpoch = w.pageEpoch;
}
void Scene::collect(const World& w, float aspect, bool full, int height) {
    reconcile(w);
    instanceCount = culled = 0;
    lights.clear();
    draws.clear();
    deformed.clear();
    auto view = w.camera();
    float sy = tanf(view.fov * rad * .5f), sx = sy * aspect;
    std::map<std::tuple<int, int, bool>, size_t> batches;
    auto emit = [&](int mesh, int mat, M tx, const DrawPart& part) {
        auto& geom = meshes[mesh];
        V rel = tx * geom.center - view.eye;
        float z = dot(view.forward, rel), l = rel.len();
        float r = geom.radius * sqrtf(std::max({tx.x.sq(), tx.y.sq(), tx.z.sq()}));
        if (l < part.nearRange || (part.farRange > 0 && l > part.farRange) || z - r > view.farPlane) {
            culled++;
            return;
        }
        bool off = z + r < 0 || fabsf(dot(view.horizontal, rel)) > z * sx + r * sqrtf(1 + sx * sx) ||
                   fabsf(dot(view.vertical, rel)) > z * sy + r * sqrtf(1 + sy * sy);
        // Keep nearby off-screen shadow casters.
        if (!full && off && (!part.shadow || l - r > 85)) {
            culled++;
            return;
        }
        auto [it, added] = batches.emplace(std::tuple{mesh, mat, part.shadow}, draws.size());
        if (added) draws.push_back({mesh, mat, part.shadow, {}});
        draws[it->second].transforms.push_back(tx);
        instanceCount++;
    };
    for (auto& [id, list] : parts) {
        auto& e = w.entities.at(id);
        if (!e.loaded || !e.visible) continue;
        M root = e.transform();
        for (auto& part : list) {
            M tx = root * part.local;
            auto& d = *part.definition;
            if (part.mesh == -3) continue;
            if (part.mesh == -2) {
                lights.push_back({tx.p, color(d.str("color", "#ffd885")) * d.num("energy", 2), -tx.z.unit(),
                                  d.num("range", 10),
                                  d.str("kind") == "spot" ? cosf(d.num("angle", 45) * rad) : -2});
            } else if (!part.model.empty()) {
                // Only use the compact actor bound for this example's skinned people.
                if (w.settings().yes("afterglow") && !e.clip.empty() && part.farRange > 0 &&
                    (tx.p - view.eye).sq() > (part.farRange + 3) * (part.farRange + 3))
                    continue;
                const auto& model = models.at(part.model);
                vector<NodePose> resolved;
                auto pose = model.pose(e.clip, (w.frame - e.clipStart) / 60.f, e.anim, w.frame, &resolved);
                if (part.definition == e.spec) follow(model, e, w.frame, pose);
                for (size_t i = 0; i < model.nodes.size(); i++) {
                    auto& node = model.nodes[i];
                    if (node.mesh < 0) continue;
                    for (auto& p : model.parts.at(node.mesh)) {
                        M transform = tx * pose[i];
                        int meshId = p.mesh;
                        if (part.skinMeshes.contains({int(i), p.mesh})) {
                            meshId = part.skinMeshes.at({int(i), p.mesh});
                            auto& vertices = deformed[meshId];
                            vertices = meshes[p.mesh].vertices;
                            if (model.shapes.contains(p.mesh)) {
                                auto& targets = model.shapes.at(p.mesh);
                                for (size_t t = 0; t < targets.size(); t++) {
                                    float amount = resolved[i].morph[t];
                                    if (amount == 0) continue;
                                    auto& delta = targets[t];
                                    for (size_t k = 0; k < vertices.size(); k++) {
                                        if (!delta.position.empty())
                                            vertices[k].p += delta.position[k] * amount;
                                        if (!delta.normal.empty()) vertices[k].n += delta.normal[k] * amount;
                                    }
                                }
                            }
                            if (node.skin >= 0 && model.weights.contains(p.mesh)) {
                                auto& skin = model.skins.at(node.skin);
                                auto& weight = model.weights.at(p.mesh);
                                vector<M> palette;
                                for (size_t j = 0; j < skin.joints.size(); j++)
                                    palette.push_back(pose.at(skin.joints[j]) * skin.inverse.at(j));
                                for (size_t k = 0; k < vertices.size(); k++) {
                                    V pos{}, n{};
                                    for (int j = 0; j < 4; j++) {
                                        float influence = weight[k].weight[j];
                                        if (influence <= 0) continue;
                                        auto& joint = palette.at(weight[k].bones[j]);
                                        pos += (joint * vertices[k].p) * influence;
                                        n += joint.dir(vertices[k].n) * influence;
                                    }
                                    vertices[k].p = pos;
                                    vertices[k].n = n.unit();
                                }
                                transform = tx;
                            } else
                                for (auto& v : vertices)
                                    v.n = v.n.unit();
                            // Animated bounds must also cover targets outside the bind pose.
                            auto& output = meshes[meshId];
                            V lo = vertices.front().p, hi = lo;
                            for (auto& v : vertices)
                                for (int k = 0; k < 3; k++) {
                                    lo[k] = std::min(lo[k], v.p[k]);
                                    hi[k] = std::max(hi[k], v.p[k]);
                                }
                            output.center = (lo + hi) * .5f;
                            output.radius = (hi - lo).len() * .5f;
                        }
                        emit(meshId, d.has("mat") ? part.material : p.material, transform, part);
                    }
                }
            } else if (d.str("kind") == "particles") {
                Rng rand{hashId(id)};
                V spread = vec(d.at("area"), one * 2), drift = vec(d.at("drift"), {.05f, .03f, 0});
                float life = d.num("lifetime", 4);
                for (int i = 0; i < d.integer("count", 72); i++) {
                    float t = fmodf(w.frame / 60.f + rand.unit() * life, life);
                    V p = rand.cube() * spread + up * (rand.range(.09f, .6f) * t) + drift * (t * t * .5f);
                    float k = rand.range(.2f, 1.f) * sinf(pi * t / life);
                    if (k > .02f) emit(part.mesh, part.material, tx * M::pose(p, {}, one * k), part);
                }
            } else if (part.instances.empty())
                emit(part.mesh, part.material, tx, part);
            else {
                auto& def = *part.definition;
                if (def.has("area") && !def.has("instances") && part.farRange > 0) {
                    float span = vec(def.at("area")).len() * .5f;
                    float scale = sqrtf(std::max({tx.x.sq(), tx.y.sq(), tx.z.sq()}));
                    float extent = scale * (span + meshes[part.mesh].radius * def.at("scales")[1].f(1.3f));
                    if ((tx.p - view.eye).len() > part.farRange + extent) {
                        culled += part.instances.size();
                        continue;
                    }
                }
                for (auto& inst : part.instances)
                    emit(part.mesh, part.material, tx * inst, part);
            }
        }
    }
    drawPeers(w);
    if (!hierarchies.empty()) virtualDraw(w, aspect, full, height);
    std::sort(lights.begin(), lights.end(),
              [&](auto& a, auto& b) { return (a.pos - view.eye).sq() < (b.pos - view.eye).sq(); });
}
} // namespace hn
