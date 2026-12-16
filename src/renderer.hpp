#pragma once
#include "platform.hpp"
#include "geometry.hpp"
namespace hn {
J gpuReport();
class Renderer {
    struct Impl;
    std::unique_ptr<Impl> impl;

  public:
    Renderer(int width, int height, const string& quality, const string& driver, HWND window = nullptr);
    ~Renderer();
    void releaseScene();
    void draw(const World& w, Scene& scene, bool present = true, bool measure = false);
    void sync();
    J capture(const fs::path& file);
    J metrics() const;
};
} // namespace hn
