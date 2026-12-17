#include "checks.hpp"
#include "renderer.hpp"
#include "winclient.hpp"
#include <shellapi.h>
#include <objbase.h>
#include <chrono>
#include <numeric>
#include <thread>
#include <iostream>
namespace hn {
using Clock = std::chrono::steady_clock;
J trace(World&, Scene&, int, int, const J&);
namespace {

J errorResult(const string& why) {
    return J{{"ok", false}, {"errors", A{why}}};
}
} // namespace
struct App {
    fs::path root, savePath, session;
    std::unique_ptr<World> world;
    std::unique_ptr<Scene> scene;
    std::unique_ptr<Window> window;
    std::unique_ptr<WindowsClient> network;
    int targetUpdates = 0;
    std::unique_ptr<Renderer> renderer;
    Sound sound;
    int width, height, limit;
    string quality, driver;
    bool running = true, play, visual;
    explicit App(const J& request)
        : sound(request.yes("play") && !request.yes("mute") && !request.yes("headless")) {
        play = request.yes("play");
        visual = play && !request.yes("headless");
        root = path(request.str("folder"));
        session = path(request.str("session"));
        savePath = path(request.str("savefile", utf8(root / "progress.json")));
        auto project = readJson(path(request.str("source", utf8(root / "game.json"))));
        width = int(request.at("resolution")[0].real(1280));
        height = int(request.at("resolution")[1].real(720));
        require(width >= 320 && width <= 7680 && height >= 180 && height <= 4320, "Invalid output dimensions");
        limit = request.integer("limit");
        quality = request.str("quality", project.str("quality", "medium"));
        driver = request.str("driver", "auto");
        load(std::move(project), request.at("restore"));
        world->hud = request.yes("hud", true);
        world->paused = request.yes("paused");
        if (request.has("endpoint")) {
            targetUpdates = request.integer("updates");
            scene->prepareAvatars();
            network = std::make_unique<WindowsClient>(request.str("endpoint"), *world, request.str("profile"));
        }
        if (visual) {
            window = std::make_unique<Window>(width, height, world->data.str("title") + "  |  HAEON",
                                              session.empty() && !limit);
            graphics().draw(*world, *scene);
        }
    }
    void load(J data, const J& save = J{}) {
        auto next = std::make_unique<World>(std::move(data), root, save);
        auto resources = std::make_unique<Scene>(*next);
        if (world) {
            next->hud = world->hud;
            next->paused = world->paused;
        }
        if (renderer) renderer->releaseScene();
        sound.clear();
        scene = std::move(resources);
        world = std::move(next);
    }
    Renderer& graphics() {
        if (!renderer)
            renderer =
                std::make_unique<Renderer>(width, height, quality, driver, window ? window->handle : nullptr);
        return *renderer;
    }
    J status() const {
        auto s = world->status();
        s["geometry"] = scene->virtualStats;
        s["metrics"] = renderer ? renderer->metrics() : J{{"renderer", "none"}};
        return s;
    }
    J benchmark(const J& op) {
        int n = op.integer("frames", 120);
        require(n > 0 && n <= 216000, "Invalid benchmark length");
        auto& gpu = graphics();
        for (int i = 0; i < 12; i++)
            gpu.draw(*world, *scene, false, true);
        gpu.sync();
        vector<double> elapsed;
        for (int i = 0; i < n; i++) {
            if (window) window->pump();
            auto begin = Clock::now();
            gpu.draw(*world, *scene, false, true);
            gpu.sync();
            elapsed.push_back(std::chrono::duration<double, std::milli>(Clock::now() - begin).count());
        }
        double average = std::accumulate(elapsed.begin(), elapsed.end(), 0.) / n;
        std::sort(elapsed.begin(), elapsed.end());
        return J{{"frames", n},
                 {"mean_ms", average},
                 {"fps", 1000. / average},
                 {"p95_ms", elapsed[size_t(ceil(n * .95)) - 1]},
                 {"metrics", gpu.metrics()},
                 {"method", "offscreen GPU completion per frame"}};
    }
    J perform(const J& ops) {
        A results, errors;
        for (auto& op : ops.items()) {
            try {
                string name = op.str("op");
                if (name == "wind") results.push_back(scene->wind(*world, op));
                else if (name == "pose")
                    results.push_back(scene->skeleton(*world, op.str("id"), op.at("anchors")));
                else if (name == "geometry") {
                    world->pump(true);
                    scene->blockGeometry = op.yes("wait", true);
                    scene->collect(*world, float(width) / height, false, height);
                    scene->blockGeometry = false;
                    results.push_back(scene->virtualStats);
                } else if (name == "rt") {
                    auto& config = world->data["world"];
                    config["raytrace"] = op.yes("enabled");
                    if (op.has("textureMB")) config["rayTextureMB"] = op.at("textureMB");
                    if (op.has("denoise")) config["rayDenoise"] = op.at("denoise");
                    if (op.has("backend")) config["rayBackend"] = op.at("backend");
                    if (op.has("bounces")) config["rayBounces"] = op.at("bounces");
                    if (op.has("accumulate")) config["rayAccumulate"] = op.at("accumulate");
                } else if (name == "trial" || name == "rival") {
                    results.push_back(world->raceOperation(op));
                } else if (name == "step") {
                    Input keys{op.at("move")[0].f(), op.at("move")[1].f(), op.yes("sprint"), op.yes("jump"),
                               op.yes("use")};
                    for (auto& key : op.at("buttons").items())
                        keys.buttons.push_back(key.text());
                    world->look(op.at("look"));
                    int n = op.integer("frames", 1);
                    require(n >= 1 && n <= 216000, "Invalid frame count");
                    for (int i = 0; i < n && !world->won; i++) {
                        world->tick(keys);
                        keys.buttons.clear();
                        if (window && i % 120 == 0) window->pump();
                    }
                } else if (name == "state")
                    results.push_back(status());
                else if (name == "inspect" || name == "contacts" || name == "ray" || name == "sweep" ||
                         name == "path")
                    results.push_back(world->query(op));
                else if (name == "stream") {
                    world->pump(op.yes("wait", true));
                    results.push_back(world->streamInfo());
                } else if (name == "assert")
                    verify(op.at("check"), status());
                else if (name == "reset")
                    load(world->data);
                else if (name == "restore")
                    load(world->data, op.at("snapshot"));
                else if (name == "reload")
                    load(readJson(path(op.str("source"))));
                else if (name == "audit") {
                    auto report = scene->audit(*world);
                    for (auto& [id, ext] : report.at("assets").fields())
                        if (ext.text() == ".png" || ext.text() == ".jpg" || ext.text() == ".jpeg")
                            decodeImage(bytesOf(world->asset(id)));
                    results.push_back(std::move(report));
                } else if (name == "trace") {
                    world->pump(true);
                    results.push_back(trace(*world, *scene, width, height, op));
                } else if (name == "capture") {
                    auto file = path(op.str("path"));
                    require(file.extension() == ".png", "PNG extension required");
                    world->pump(true);
                    auto& gpu = graphics();
                    scene->blockGeometry = true;
                    for (int i = 0; i <= op.integer("warmup"); i++)
                        gpu.draw(*world, *scene, false);
                    scene->blockGeometry = false;
                    results.push_back(gpu.capture(file));
                } else if (name == "benchmark")
                    results.push_back(benchmark(op));
                else if (name == "quit") {
                    running = false;
                    break;
                } else {
                    if (name == "clip" || (name == "layer" && op.has("clip"))) {
                        auto& e = world->entity(op.str("id"));
                        auto model = scene->models.find(e.spec->str("asset"));
                        require(model != scene->models.end() && model->second.clips.contains(op.str("clip")),
                                "Invalid animation clip");
                    }
                    world->action(op);
                    if (name == "warp") world->pump(true);
                }
            } catch (std::exception& e) {
                errors.push_back(e.what());
                break;
            }
        }
        auto s = status();
        s["results"] = std::move(results);
        s["ok"] = errors.empty();
        s["errors"] = std::move(errors);
        return s;
    }
    void receive() {
        vector<fs::path> jobs;
        for (auto& item : fs::directory_iterator(session / "in"))
            if (item.path().extension() == ".json") jobs.push_back(item.path());
        std::sort(jobs.begin(), jobs.end());
        if (jobs.empty()) return;
        auto file = jobs.front();
        J job = readJson(file);
        fs::remove(file);
        auto out = path(job.str("out"));
        require(out.parent_path() == session / "out" && out.extension() == ".json",
                "Reply path outside session");
        writeJson(out, perform(job.at("ops")));
    }
    void loop() {
        auto last = Clock::now();
        double lag = 0;
        int frames = 0;
        while (running) {
            if (!session.empty()) receive();
            if (!running) break;
            if (window) {
                window->pump();
                if (!window->open) break;
                if (!network && window->pressed('R')) {
                    load(world->data);
                    world->paused = false;
                }
                if (!network && window->pressed('P')) world->paused = !world->paused;
                if (window->pressed(VK_F1)) world->hud = !world->hud;
                if (!network && window->pressed(VK_F5)) {
                    writeJson(savePath, world->snapshot());
                    world->message = "진행 상황을 저장했습니다";
                    world->messageUntil = world->frame + 110;
                }
                if (!network && window->pressed(VK_F9) && fs::exists(savePath)) {
                    try {
                        load(world->data, readJson(savePath));
                    } catch (std::exception&) {
                        world->message = "저장 파일을 불러올 수 없습니다";
                        world->messageUntil = world->frame + 120;
                    }
                }
            }
            auto now = Clock::now();
            lag += std::min(.125, std::chrono::duration<double>(now - last).count());
            last = now;
            while (lag >= 1. / 60) {
                if (network) {
                    network->poll(*world, window ? window->readInput(*world) : Input{}, targetUpdates);
                    if (targetUpdates > 0 && network->updates >= targetUpdates) {
                        running = false;
                        break;
                    }
                } else if (!world->paused && !world->won)
                    world->tick(window ? window->readInput(*world) : Input{});
                lag -= 1. / 60;
            }
            sound.update(*world);
            if (window)
                graphics().draw(*world, *scene);
            else
                std::this_thread::sleep_for(std::chrono::milliseconds(5));
            if (limit && ++frames >= limit) break;
        }
        if (!session.empty()) writeJson(session / "closed", J::obj());
    }
};
int run(int argc, wchar_t** argv) {
    fs::path reply, ready, log;
    bool job = argc == 3 && std::wstring(argv[1]) == L"--job";
    try {
        J request;
        if (job) {
            request = readJson(argv[2]);
            reply = path(request.str("out"));
            ready = path(request.str("ready"));
            log = path(request.str("log"));
        } else {
            fs::path folder = executableFolder() / "game";
            request = J{{"folder", utf8(folder)}, {"play", true}};
            // Choose an integer 16:9 client area that fits the work area.
            if (fs::exists(folder / "game.json") &&
                readJson(folder / "game.json").at("world").yes("afterglow")) {
                RECT desktop{};
                SystemParametersInfoW(SPI_GETWORKAREA, 0, &desktop, 0);
                int scale = std::clamp(std::min(int(desktop.right - desktop.left - 48) / 16,
                                                int(desktop.bottom - desktop.top - 80) / 9),
                                       40, 96);
                request["resolution"] = A{scale * 16, scale * 9};
            }
            for (int i = 1; i < argc; i++) {
                std::wstring arg = argv[i];
                if (arg == L"--headless")
                    request["headless"] = true;
                else if (arg == L"--mute")
                    request["mute"] = true;
                else if (arg == L"--frames" && i + 1 < argc)
                    request["limit"] = std::stoi(argv[++i]);
                else if (arg == L"--warp")
                    request["driver"] = "warp";
                else
                    throw std::runtime_error("Unknown argument " + narrow(arg));
            }
        }
        if (request.yes("probe")) {
            writeJson(reply, gpuReport());
            return 0;
        }
        App app(request);
        if (app.play) {
            if (!ready.empty())
                writeJson(ready, J{{"ok", true},
                                   {"pid", int(GetCurrentProcessId())},
                                   {"revision", app.world->data.str("revision")}});
            app.loop();
            if (app.network && !reply.empty()) {
                auto& w = *app.world;
                writeJson(reply, J{{"ok", true},
                                   {"frame", w.frame},
                                   {"players", int(w.remote.fields().size())},
                                   {"updates", app.network->updates},
                                   {"zone", app.network->zone()},
                                   {"resumed", app.network->resumed},
                                   {"at", w.player.feet.json()},
                                   {"state", w.state},
                                   {"won", w.won}});
            }
        } else {
            auto report = app.perform(request.at("ops"));
            writeJson(reply, report);
            return report.yes("ok") ? 0 : 2;
        }
        return 0;
    } catch (const std::exception& e) {
        auto err = errorResult(e.what());
        try {
            if (!log.empty()) std::ofstream(log) << e.what();
            if (!ready.empty() && !fs::exists(ready)) writeJson(ready, err);
            if (!reply.empty()) writeJson(reply, err);
        } catch (...) {
        }
        if (!job) MessageBoxW(nullptr, wide(e.what()).c_str(), L"Haeon Native", MB_ICONERROR);
        return 2;
    }
}
} // namespace hn
int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    SetProcessDPIAware();
    auto hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    int n = 0;
    auto argv = CommandLineToArgvW(GetCommandLineW(), &n);
    int exit = hn::run(n, argv);
    LocalFree(argv);
    if (SUCCEEDED(hr)) CoUninitialize();
    return exit;
}
