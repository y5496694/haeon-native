#pragma once
#include "rays.hpp"
struct ID3D11Device;
struct ID3D11DeviceContext;
struct ID3D11Texture2D;
namespace hn {
class GpuPath {
    struct Impl;
    std::unique_ptr<Impl> impl;

  public:
    GpuPath(ID3D11Device*, ID3D11DeviceContext*, int width, int height, const string& backend);
    ~GpuPath();
    void draw(const World&, const Scene&, const Rays&, const void* view, size_t size, bool changed, int depth,
              int samples, int denoise, ID3D11Texture2D*);
    void restartIfFull();
    J stats() const;
};
} // namespace hn
