#include "geometry.hpp"
#include <iostream>
using namespace hn;
int main(int argc, char** argv) try {
    require(argc == 2, "Provide example path");
    auto folder = path(argv[1]);
    J data = readJson(folder / "project.json");
    for (auto& [_, e] : data["entities"].members())
        if (e.has("prefab")) {
            J p = data.at("prefabs").at(e.str("prefab"));
            for (auto& [k, v] : e.fields())
                p[k] = v;
            e = p;
        }
    World w(data, folder);
    Scene scene(w);
    scene.collect(w, 16.f / 9);
    std::cout << "instances " << scene.instanceCount << " meshes " << scene.meshes.size() << " batches "
              << scene.draws.size() << "\n";
    require(scene.instanceCount > 1000 && scene.draws.size() < 250, "Unbatched scene");
    auto ops = readJson(folder / "route.json");
    for (auto& op : ops.items()) {
        if (op.str("op") == "step") {
            for (int i = 0; i < op.integer("frames"); i++)
                w.tick({op.at("move")[0].f(), op.at("move")[1].f()});
            std::cout << w.frame << " " << w.player.feet.json().dump() << " " << w.state.dump() << "\n";
        }
    }
    require(w.won && w.state.num("light") == 3, "Player failed to reach gate");
    auto save = w.snapshot();
    World restored(data, folder, save);
    require(restored.snapshot() == save, "Restore diverged");
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
