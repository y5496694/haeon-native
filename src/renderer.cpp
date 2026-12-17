#include "renderer.hpp"
#include "rays.hpp"
#include "pathgpu.hpp"
#include <d3d11.h>
#include <wrl/client.h>
#include <cstring>
#include "MainVS.h"
#include "ShadowVS.h"
#include "ScreenVS.h"
#include "MainPS.h"
#include "SkyPS.h"
#include "BloomPS.h"
#include "ResolvePS.h"

namespace hn {
using Microsoft::WRL::ComPtr;
namespace {
struct Target {
    ComPtr<ID3D11Texture2D> texture;
    ComPtr<ID3D11RenderTargetView> color;
    ComPtr<ID3D11DepthStencilView> depth;
    ComPtr<ID3D11ShaderResourceView> srv;
};
struct Buffers {
    size_t version = 0;
    ComPtr<ID3D11Buffer> vertices, indices;
    UINT count = 0;
};
struct GpuLight {
    F4 positionRange, radianceCos, axis;
};
struct Frame {
    F4 eyeTime, rightTan, upTan, forwardFar, sunPower, sunlightCloud, ambientFill, horizonFog, zenithScatter,
        mistVolume, grade, display;
    F4 shadowX, shadowY, cascade[2];
    GpuLight lights[16];
    F4 raySettings;
};
struct Surface {
    F4 baseRough, params, shallowAccent, flags, toon, shade, ink, rim;
};
struct Instance {
    F4 x, y, z;
};
static_assert(sizeof(Frame) == 1040 && sizeof(Surface) == 128 && sizeof(Instance) == 48 &&
              sizeof(Vertex) == 32);
} // namespace
struct Renderer::Impl {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<IDXGISwapChain> swap;
    ComPtr<ID3D11VertexShader> mainVS, shadowVS, screenVS;
    ComPtr<ID3D11PixelShader> mainPS, skyPS, bloomPS, resolvePS;
    ComPtr<ID3D11Buffer> frame, instances, pass[3];
    bool hasInk = false;
    ComPtr<ID3D11InputLayout> layout;
    ComPtr<ID3D11RasterizerState> raster;
    ComPtr<ID3D11SamplerState> linear, repeat, compare;
    ComPtr<ID3D11Query> fence;
    vector<Buffers> meshes;
    vector<ComPtr<ID3D11Buffer>> surfaces;
    std::map<string, ComPtr<ID3D11ShaderResourceView>> maps;
    Target wet, wetDepth, hdr, depth, shadow, glow, output, overlay;
    ComPtr<ID3D11Texture2D> staging;
    vector<Instance> packed;
    vector<UINT> offsets;
    UINT capacity = 0;
    int width, height, quality, resolution;
    int rw = 0, rh = 0;
    ComPtr<ID3D11DepthStencilState> depthEqual;
    string adapter;
    Hud hud;
    vector<uint32_t> flatHud;
    J info = J::obj();
    Rays rays;
    std::unique_ptr<GpuPath> transport;
    string selected;
    ComPtr<ID3D11ShaderResourceView> rayBuffer[2];
    template <class T> void structured(const vector<T>& src, int index) {
        rayBuffer[index].Reset();
        if (src.empty()) return;
        D3D11_BUFFER_DESC desc{};
        desc.ByteWidth = UINT(sizeof(T) * src.size());
        desc.StructureByteStride = sizeof(T);
        desc.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        desc.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        desc.Usage = D3D11_USAGE_IMMUTABLE;
        D3D11_SUBRESOURCE_DATA init{src.data(), 0, 0};
        ComPtr<ID3D11Buffer> b;
        checkHr(device->CreateBuffer(&desc, &init, &b), "GPU ray buffer");
        D3D11_SHADER_RESOURCE_VIEW_DESC view{};
        view.ViewDimension = D3D11_SRV_DIMENSION_BUFFER;
        view.Buffer.NumElements = UINT(src.size());
        checkHr(device->CreateShaderResourceView(b.Get(), &view, &rayBuffer[index]), "GPU ray view");
    }
    int calls = 0, triangles = 0;
    Impl(int w, int h, const string& level, const string& driver, HWND window)
        : width(w), height(h), quality(level == "low"    ? 0
                                       : level == "high" ? 2
                                                         : 1),
          resolution(quality == 2   ? 2048
                     : quality == 1 ? 1280
                                    : 768),
          hud(w, h) {
        DXGI_SWAP_CHAIN_DESC sc{};
        sc.BufferCount = 2;
        sc.BufferDesc.Width = w;
        sc.BufferDesc.Height = h;
        sc.BufferDesc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
        sc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        sc.OutputWindow = window;
        sc.SampleDesc.Count = 1;
        sc.Windowed = TRUE;
        sc.SwapEffect = DXGI_SWAP_EFFECT_DISCARD;
        D3D_FEATURE_LEVEL feature = D3D_FEATURE_LEVEL_11_0;
        auto init = [&](D3D_DRIVER_TYPE mode) {
            return D3D11CreateDeviceAndSwapChain(
                nullptr, mode, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, &feature, 1, D3D11_SDK_VERSION,
                window ? &sc : nullptr, window ? swap.ReleaseAndGetAddressOf() : nullptr,
                device.ReleaseAndGetAddressOf(), nullptr, ctx.ReleaseAndGetAddressOf());
        };
        HRESULT result = init(driver == "warp" ? D3D_DRIVER_TYPE_WARP : D3D_DRIVER_TYPE_HARDWARE);
        if (FAILED(result) && driver == "auto") result = init(D3D_DRIVER_TYPE_WARP);
        checkHr(result, "D3D11 initialization");
        ComPtr<IDXGIDevice> dx;
        ComPtr<IDXGIAdapter> gpu;
        DXGI_ADAPTER_DESC desc{};
        checkHr(device.As(&dx), "Query adapter");
        checkHr(dx->GetAdapter(&gpu), "Get adapter");
        gpu->GetDesc(&desc);
        adapter = narrow(desc.Description);
        if (window) {
            checkHr(swap->GetBuffer(0, IID_PPV_ARGS(&output.texture)), "Back buffer");
            checkHr(device->CreateRenderTargetView(output.texture.Get(), nullptr, &output.color),
                    "Back buffer RTV");
        } else
            output = makeTarget(w, h, DXGI_FORMAT_B8G8R8A8_UNORM);
        int ss = quality == 2 && w <= 2560 && h <= 1440 ? 2 : 1;
        rw = w * ss;
        rh = h * ss;
        hdr = makeTarget(rw, rh, DXGI_FORMAT_R16G16B16A16_FLOAT);
        depth = makeTarget(rw, rh, DXGI_FORMAT_R32_TYPELESS);
        D3D11_DEPTH_STENCIL_DESC ds{};
        ds.DepthEnable = TRUE;
        ds.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL;
        ds.DepthFunc = D3D11_COMPARISON_LESS_EQUAL;
        checkHr(device->CreateDepthStencilState(&ds, &depthEqual), "Depth comparison");
        shadow = makeTarget(resolution * 2, resolution, DXGI_FORMAT_R32_TYPELESS);
        glow = makeTarget(w / 4, h / 4, DXGI_FORMAT_R16G16B16A16_FLOAT);
        overlay = makeTarget(w, h, DXGI_FORMAT_B8G8R8A8_UNORM);
        auto vs = [&](auto& code, auto& outputVS) {
            checkHr(device->CreateVertexShader(code, sizeof(code), nullptr, &outputVS), "Vertex shader");
        };
        auto ps = [&](auto& code, auto& outputPS) {
            checkHr(device->CreatePixelShader(code, sizeof(code), nullptr, &outputPS), "Pixel shader");
        };
        vs(code_MainVS, mainVS);
        vs(code_ShadowVS, shadowVS);
        vs(code_ScreenVS, screenVS);
        ps(code_MainPS, mainPS);
        ps(code_SkyPS, skyPS);
        ps(code_BloomPS, bloomPS);
        ps(code_ResolvePS, resolvePS);
        D3D11_INPUT_ELEMENT_DESC input[] = {
            {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0},
            {"NORMAL", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12, D3D11_INPUT_PER_VERTEX_DATA, 0},
            {"TEXCOORD", 0, DXGI_FORMAT_R32G32_FLOAT, 0, 24, D3D11_INPUT_PER_VERTEX_DATA, 0},
            {"INSTANCE", 0, DXGI_FORMAT_R32G32B32A32_FLOAT, 1, 0, D3D11_INPUT_PER_INSTANCE_DATA, 1},
            {"INSTANCE", 1, DXGI_FORMAT_R32G32B32A32_FLOAT, 1, 16, D3D11_INPUT_PER_INSTANCE_DATA, 1},
            {"INSTANCE", 2, DXGI_FORMAT_R32G32B32A32_FLOAT, 1, 32, D3D11_INPUT_PER_INSTANCE_DATA, 1}};
        checkHr(device->CreateInputLayout(input, 6, code_MainVS, sizeof(code_MainVS), &layout), "Input layout");
        D3D11_RASTERIZER_DESC rs{};
        rs.CullMode = D3D11_CULL_NONE;
        rs.FillMode = D3D11_FILL_SOLID;
        rs.DepthClipEnable = TRUE;
        checkHr(device->CreateRasterizerState(&rs, &raster), "Rasterizer");
        D3D11_SAMPLER_DESC sd{};
        sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_WRAP;
        sd.Filter = D3D11_FILTER_ANISOTROPIC;
        sd.MaxAnisotropy = 8;
        sd.MaxLOD = D3D11_FLOAT32_MAX;
        sd.ComparisonFunc = D3D11_COMPARISON_NEVER;
        checkHr(device->CreateSamplerState(&sd, &repeat), "Texture sampling");
        sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR;
        sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        checkHr(device->CreateSamplerState(&sd, &linear), "Image sampling");
        sd.Filter = D3D11_FILTER_COMPARISON_MIN_MAG_LINEAR_MIP_POINT;
        sd.ComparisonFunc = D3D11_COMPARISON_LESS_EQUAL;
        checkHr(device->CreateSamplerState(&sd, &compare), "PCF sampling");
        frame = buffer(sizeof(Frame), D3D11_BIND_CONSTANT_BUFFER);
        for (UINT i = 0; i < 3; i++) {
            UINT cb[] = {i, 0, 0, 0};
            pass[i] = buffer(16, D3D11_BIND_CONSTANT_BUFFER, cb);
        }
        D3D11_QUERY_DESC q{D3D11_QUERY_EVENT, 0};
        checkHr(device->CreateQuery(&q, &fence), "Completion query");
    }
    Target makeTarget(int w, int h, DXGI_FORMAT format) {
        Target t;
        D3D11_TEXTURE2D_DESC d{};
        d.Width = w;
        d.Height = h;
        d.Format = format;
        d.ArraySize = d.MipLevels = d.SampleDesc.Count = 1;
        bool isDepth = format == DXGI_FORMAT_R32_TYPELESS;
        d.BindFlags =
            D3D11_BIND_SHADER_RESOURCE | (isDepth ? D3D11_BIND_DEPTH_STENCIL : D3D11_BIND_RENDER_TARGET);
        checkHr(device->CreateTexture2D(&d, nullptr, &t.texture), "Render target");
        if (isDepth) {
            D3D11_DEPTH_STENCIL_VIEW_DESC view{};
            view.Format = DXGI_FORMAT_D32_FLOAT;
            view.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D;
            checkHr(device->CreateDepthStencilView(t.texture.Get(), &view, &t.depth), "Depth buffer");
        } else
            checkHr(device->CreateRenderTargetView(t.texture.Get(), nullptr, &t.color), "Color buffer");
        D3D11_SHADER_RESOURCE_VIEW_DESC shader{};
        shader.Format = isDepth ? DXGI_FORMAT_R32_FLOAT : format;
        shader.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D;
        shader.Texture2D.MipLevels = 1;
        checkHr(device->CreateShaderResourceView(t.texture.Get(), &shader, &t.srv), "Shader resource");
        return t;
    }
    ComPtr<ID3D11Buffer> buffer(size_t bytes, UINT bind, const void* initial = nullptr) {
        require(bytes && bytes <= 0x7fffffffu, "Invalid buffer size");
        D3D11_BUFFER_DESC desc{};
        desc.ByteWidth = UINT(bytes);
        desc.BindFlags = bind;
        D3D11_SUBRESOURCE_DATA data{};
        data.pSysMem = initial;
        ComPtr<ID3D11Buffer> buf;
        checkHr(device->CreateBuffer(&desc, initial ? &data : nullptr, &buf), "GPU buffer");
        return buf;
    }
    void loadMap(const World& w, const Scene& scene, const string& key) {
        if (key.empty() || maps.contains(key)) return;
        auto pixels =
            decodeImage(scene.embedded.contains(key) ? scene.embedded.at(key) : bytesOf(w.asset(key)));
        D3D11_TEXTURE2D_DESC d{};
        d.Width = pixels.w;
        d.Height = pixels.h;
        d.ArraySize = d.SampleDesc.Count = 1;
        d.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        d.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
        d.MiscFlags = D3D11_RESOURCE_MISC_GENERATE_MIPS;
        ComPtr<ID3D11Texture2D> resource;
        checkHr(device->CreateTexture2D(&d, nullptr, &resource), "Texture allocation");
        ctx->UpdateSubresource(resource.Get(), 0, nullptr, pixels.data.data(), pixels.w * 4, 0);
        checkHr(device->CreateShaderResourceView(resource.Get(), nullptr, &maps[key]), "Texture view");
        ctx->GenerateMips(maps.at(key).Get());
    }
    void upload(const World& w, const Scene& scene) {
        meshes.resize(scene.meshes.size());
        for (size_t k = 0; k < scene.meshes.size(); k++) {
            auto& m = scene.meshes[k];
            if (meshes[k].version == m.version) continue;
            if (!m.version) {
                meshes[k] = {};
                continue;
            }
            Buffers b;
            b.version = m.version;
            b.vertices =
                buffer(m.vertices.size() * sizeof(Vertex), D3D11_BIND_VERTEX_BUFFER, m.vertices.data());
            b.indices = buffer(m.indices.size() * sizeof(uint32_t), D3D11_BIND_INDEX_BUFFER, m.indices.data());
            b.count = UINT(m.indices.size());
            meshes[k] = std::move(b);
        }
        if (surfaces.empty()) {
            loadMap(w, scene, w.settings().str("environment"));
            hasInk = false;
            auto& t = w.settings().at("toon");
            for (auto& m : scene.materials) {
                if (m.style == 5 && t.num("outline", 1.3f) > 0) hasInk = true;
                loadMap(w, scene, m.albedo);
                loadMap(w, scene, m.normal);
                loadMap(w, scene, m.orm);
                Surface mat = {
                    {m.base, m.roughness},
                    {m.metal, m.emission, float(m.style), m.scale},
                    {m.shallow, m.accent},
                    {float(!m.albedo.empty()), float(!m.normal.empty()), float(!m.orm.empty()), m.opacity},
                    {t.num("edge", .12f), t.num("softness", .055f), t.num("highlight", .23f),
                     t.num("mix", .94f)},
                    {color(t.str("shade", "#938bc4")), t.num("bounce", .14f)},
                    {color(t.str("ink", "#251d37")), t.num("outline", 1.3f)},
                    {color(t.str("rimColor", "#ffe0b0")), t.num("rim", .42f)}};
                surfaces.push_back(buffer(sizeof(mat), D3D11_BIND_CONSTANT_BUFFER, &mat));
            }
        }
        for (auto& [id, v] : scene.deformed)
            ctx->UpdateSubresource(meshes.at(id).vertices.Get(), 0, nullptr, v.data(), 0, 0);
        packed.clear();
        offsets.clear();
        for (auto& draw : scene.draws) {
            offsets.push_back(UINT(packed.size()));
            for (auto& t : draw.transforms)
                packed.push_back({{t.x, t.p.x}, {t.y, t.p.y}, {t.z, t.p.z}});
        }
        if (!packed.empty()) {
            UINT bytes = UINT(sizeof(Instance) * packed.size());
            if (capacity < bytes) {
                capacity = bytes + 4096;
                instances = buffer(capacity, D3D11_BIND_VERTEX_BUFFER);
            }
            D3D11_BOX region{0, 0, 0, bytes, 1, 1};
            ctx->UpdateSubresource(instances.Get(), 0, &region, packed.data(), 0, 0);
        }
    }
    Frame globals(const World& w, const Scene& scene) {
        Frame f{};
        auto cam = w.camera();
        float sy = tanf(cam.fov * rad * .5f);
        if (w.data.has("circuit")) {
            bool preview = w.state.str("phase") == "ready" || w.won;
            sy *= std::clamp((preview ? 1.71f : .97f) * height / width, 1.f, preview ? 3.6f : 1.85f);
        }
        f.eyeTime = {cam.eye, w.frame / 60.f};
        f.rightTan = {cam.horizontal, sy * width / height};
        f.upTan = {cam.vertical, sy};
        f.forwardFar = {cam.forward, cam.farPlane};
        auto& d = w.settings();
        auto sun = vec(d.at("sun"), {.42f, .3f, -1}).unit();
        f.sunPower = {sun, d.num("energy", 2)};
        f.sunlightCloud = {color(d.str("sunlight", "#ffdfae")), d.num("clouds", .51f)};
        f.ambientFill = {color(d.str("ambient", "#b8d2ec")), d.num("fill", .79f)};
        f.horizonFog = {color(d.str("horizon", "#ffc88f")), d.num("fog", .008f)};
        f.zenithScatter = {color(d.str("zenith", "#1e628c")), d.num("scatter", .1f)};
        f.mistVolume = {color(d.str("mist", "#92b2c9")), d.num("volume")};
        f.grade = {d.num("exposure", 1), d.num("contrast", 1.05f), d.num("saturation", 1.12f),
                   d.num("bloom", .2f)};
        int count = std::min(16, int(scene.lights.size()));
        f.display = {1.f / width, 1.f / height, float(count), float(quality)};
        for (int i = 0; i < count; i++) {
            auto& l = scene.lights[i];
            f.lights[i] = {{l.pos, l.range}, {l.tint, l.cosAngle}, {l.dir, 0}};
        }
        V x = cross(fabsf(sun.y) > .99f ? right : up, sun).unit(), y = cross(sun, x);
        f.shadowX = {x, d.yes("shadows", true) ? 1.f / resolution : 0};
        f.shadowY = {y, d.has("environment") ? d.num("ibl", 1) : 0};
        for (int i = 0; i < 2; i++) {
            float range = i ? 82.f : 22.f, texel = range * 2 / resolution;
            V pos = cam.eye + cam.forward * range * .52f;
            pos += x * (roundf(dot(pos, x) / texel) * texel - dot(pos, x)) +
                   y * (roundf(dot(pos, y) / texel) * texel - dot(pos, y));
            f.cascade[i] = {pos, 1.f / range};
        }
        return f;
    }
    void viewport(int w, int h, int x = 0) {
        D3D11_VIEWPORT vp{float(x), 0, float(w), float(h), 0, 1};
        ctx->RSSetViewports(1, &vp);
    }
    void batches(const Scene& scene, bool cast, bool prepass = false, bool outline = false,
                 bool mirrored = false) {
        if (!cast) {
            ctx->VSSetConstantBuffers(2, 1, pass[outline ? 2 : 0].GetAddressOf());
            ctx->PSSetConstantBuffers(2, 1, pass[outline ? 2 : 0].GetAddressOf());
        }
        ctx->IASetInputLayout(layout.Get());
        ctx->VSSetShader(cast ? shadowVS.Get() : mainVS.Get(), nullptr, 0);
        ctx->PSSetShader(cast || prepass ? nullptr : mainPS.Get(), nullptr, 0);
        for (size_t j = 0; j < scene.draws.size(); j++) {
            auto& d = scene.draws[j];
            if (cast && !d.shadow) continue;
            auto& mesh = meshes.at(d.mesh);
            auto& mat = scene.materials.at(d.material);
            if (mirrored && (mat.style == 13 || mat.style == 16)) continue;
            if (outline && mat.style != 5) continue;
            if (prepass && (mat.style == 10 || mat.style == 11 || !mat.albedo.empty() || mat.opacity < 1))
                continue;
            ID3D11Buffer* streams[] = {mesh.vertices.Get(), instances.Get()};
            UINT sizes[] = {sizeof(Vertex), sizeof(Instance)}, offs[] = {0, 0};
            ctx->IASetVertexBuffers(0, 2, streams, sizes, offs);
            ctx->IASetIndexBuffer(mesh.indices.Get(), DXGI_FORMAT_R32_UINT, 0);
            ctx->VSSetConstantBuffers(1, 1, surfaces[d.material].GetAddressOf());
            if (!cast && !prepass) {
                ctx->PSSetConstantBuffers(1, 1, surfaces[d.material].GetAddressOf());
                ID3D11ShaderResourceView* textures[] = {maps[mat.albedo].Get(), maps[mat.normal].Get(),
                                                        maps[mat.orm].Get()};
                ctx->PSSetShaderResources(1, 3, textures);
            }
            ctx->DrawIndexedInstanced(mesh.count, UINT(d.transforms.size()), 0, 0, offsets[j]);
            calls++;
            triangles += mesh.count / 3 * int(d.transforms.size());
        }
    }
    void screen(ID3D11PixelShader* shader) {
        ctx->IASetInputLayout(nullptr);
        ctx->VSSetShader(screenVS.Get(), nullptr, 0);
        ctx->PSSetShader(shader, nullptr, 0);
        ctx->Draw(3, 0);
        calls++;
        triangles++;
    }
    void render(const World& w, Scene& scene, bool show, bool measure) {
        if (w.data.has("plane")) {
            auto pixels = w.draw2(width, height, true);
            if (auto fresh = hud.draw(w)) {
                flatHud.resize(pixels.size());
                std::memcpy(flatHud.data(), fresh, pixels.size() * 4);
            }
            if (w.hud && flatHud.size() == pixels.size())
                for (size_t i = 0; i < pixels.size(); ++i) {
                    auto cover = flatHud[i];
                    auto inv = 255u - (cover >> 24);
                    auto blend = [&](int b) {
                        return std::min(255u, ((pixels[i] >> b) & 255u) * inv / 255 + ((cover >> b) & 255u))
                               << b;
                    };
                    pixels[i] = 0xff000000u | blend(0) | blend(8) | blend(16);
                }
            ctx->OMSetRenderTargets(0, nullptr, nullptr);
            ctx->UpdateSubresource(output.texture.Get(), 0, nullptr, pixels.data(), width * 4, 0);
            if (show && swap) checkHr(swap->Present(1, 0), "Present");
            info = J{{"renderer", "Haeon sprites"}, {"sprites", w.sprites2.size()}};
            return;
        }
        bool rt = w.settings().yes("raytrace");
        scene.collect(w, float(width) / height, rt, height);
        string backend = rt ? w.settings().str("rayBackend", "d3d11") : "off";
        bool fullPath = rt && backend != "d3d11";
        bool changed = rt && rays.update(w, scene);
        if (fullPath && rays.tris.empty()) {
            backend = "empty";
            fullPath = false;
        }
        if (selected != backend) {
            transport.reset();
            selected.clear();
            if (fullPath) transport = std::make_unique<GpuPath>(device.Get(), ctx.Get(), rw, rh, backend);
            selected = backend;
            changed = true;
        }
        if (changed && rt && !fullPath) {
            structured(rays.nodes, 0);
            structured(rays.tris, 1);
        }
        if (!fullPath) upload(w, scene);
        auto f = globals(w, scene);
        bool night = w.settings().yes("afterglow") && !rt;
        if (night) {
            f.raySettings.w = -1;
            f.raySettings.y = -1.f - sat(fabsf(w.state.num("velocity")) / 42);
            f.display.z = std::min(14.f, f.display.z);
            const auto& car = w.entities.at("car0");
            f.lights[14].positionRange = {car.pos, 0};
            f.lights[14].axis = {car.rot * front, 0};
            f.lights[15].positionRange = {w.player.feet, w.state.yes("motorOn") ? 0.f : 1.f};
        }
        if (w.data.has("circuit") && !rt)
            f.raySettings.y = -1.f - (w.won ? 0.f : sat(w.state.num("speed") / 230));
        if (rt)
            f.raySettings = {float(rays.nodes.size()), w.settings().num("rayRange", 40),
                             w.settings().yes("rayShadows", true) ? 1.f : 0.f,
                             w.settings().num("rayRoughness", .44f)};
        ID3D11ShaderResourceView* accel[] = {rt ? rayBuffer[0].Get() : nullptr,
                                             rt ? rayBuffer[1].Get() : nullptr};
        ctx->PSSetShaderResources(9, 2, accel);
        ctx->UpdateSubresource(frame.Get(), 0, nullptr, &f, 0, 0);
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        ctx->RSSetState(raster.Get());
        ctx->VSSetConstantBuffers(0, 1, frame.GetAddressOf());
        ctx->PSSetConstantBuffers(0, 1, frame.GetAddressOf());
        ID3D11SamplerState* samplers[] = {repeat.Get(), linear.Get(), compare.Get()};
        ctx->PSSetSamplers(0, 3, samplers);
        ID3D11ShaderResourceView* none[8]{};
        ctx->PSSetShaderResources(0, 8, none);
        calls = triangles = 0;
        if (fullPath) {
            if (measure) transport->restartIfFull();
            transport->draw(w, scene, rays, &f, sizeof(f), changed, w.settings().integer("rayBounces", 1),
                            w.settings().integer("rayAccumulate", 64), w.settings().integer("rayDenoise", 2),
                            hdr.texture.Get());
            ctx->ClearDepthStencilView(depth.depth.Get(), D3D11_CLEAR_DEPTH, 1, 0);
        } else {
            if (f.shadowX.w > 0) {
                ctx->OMSetRenderTargets(0, nullptr, shadow.depth.Get());
                ctx->ClearDepthStencilView(shadow.depth.Get(), D3D11_CLEAR_DEPTH, 1, 0);
                for (int i = 0; i < 2; i++) {
                    viewport(resolution, resolution, i * resolution);
                    ctx->VSSetConstantBuffers(2, 1, pass[i].GetAddressOf());
                    batches(scene, true);
                }
            }
            if (night) {
                // Reflect the camera and its entire basis about the road plane.
                int mw = rw / 2, mh = rh / 2;
                if (!wet.color) {
                    wet = makeTarget(mw, mh, DXGI_FORMAT_R16G16B16A16_FLOAT);
                    wetDepth = makeTarget(mw, mh, DXGI_FORMAT_R32_TYPELESS);
                }
                Frame mirrored = f;
                mirrored.eyeTime.y *= -1;
                mirrored.upTan.y *= -1;
                mirrored.rightTan.y *= -1;
                mirrored.forwardFar.y *= -1;
                mirrored.raySettings.w = -2;
                ctx->PSSetShaderResources(11, 1, none);
                ctx->UpdateSubresource(frame.Get(), 0, nullptr, &mirrored, 0, 0);
                viewport(mw, mh);
                ctx->OMSetRenderTargets(1, wet.color.GetAddressOf(), nullptr);
                ctx->PSSetShaderResources(8, 1, maps[w.settings().str("environment")].GetAddressOf());
                screen(skyPS.Get());
                ctx->ClearDepthStencilView(wetDepth.depth.Get(), D3D11_CLEAR_DEPTH, 1, 0);
                ctx->OMSetRenderTargets(1, wet.color.GetAddressOf(), wetDepth.depth.Get());
                ctx->PSSetShaderResources(0, 1, shadow.srv.GetAddressOf());
                batches(scene, false, false, false, true);
                ctx->OMSetRenderTargets(0, nullptr, nullptr);
                ctx->PSSetShaderResources(11, 1, wet.srv.GetAddressOf());
                ctx->UpdateSubresource(frame.Get(), 0, nullptr, &f, 0, 0);
            }
            viewport(rw, rh);
            ctx->OMSetRenderTargets(1, hdr.color.GetAddressOf(), nullptr);
            ID3D11ShaderResourceView* env = maps[w.settings().str("environment")].Get();
            ctx->PSSetShaderResources(8, 1, &env);
            screen(skyPS.Get());
            ctx->ClearDepthStencilView(depth.depth.Get(), D3D11_CLEAR_DEPTH, 1, 0);
            ctx->OMSetRenderTargets(0, nullptr, depth.depth.Get());
            batches(scene, false, true);
            ctx->OMSetDepthStencilState(depthEqual.Get(), 0);
            ctx->OMSetRenderTargets(1, hdr.color.GetAddressOf(), depth.depth.Get());
            ctx->PSSetShaderResources(0, 1, shadow.srv.GetAddressOf());
            batches(scene, false);
            if (hasInk) batches(scene, false, false, true);
            ctx->OMSetDepthStencilState(nullptr, 0);
        }
        ctx->OMSetRenderTargets(1, glow.color.GetAddressOf(), nullptr);
        ctx->PSSetShaderResources(4, 1, hdr.srv.GetAddressOf());
        if (quality) {
            viewport(width / 4, height / 4);
            screen(bloomPS.Get());
        }
        if (auto pixels = hud.draw(w))
            ctx->UpdateSubresource(overlay.texture.Get(), 0, nullptr, pixels, width * 4, 0);
        viewport(width, height);
        ctx->OMSetRenderTargets(1, output.color.GetAddressOf(), nullptr);
        ID3D11ShaderResourceView* post[] = {glow.srv.Get(), depth.srv.Get(), overlay.srv.Get()};
        ctx->PSSetShaderResources(5, 3, post);
        screen(resolvePS.Get());
        ctx->OMSetRenderTargets(0, nullptr, nullptr);
        if (show && swap) checkHr(swap->Present(1, 0), "Present");
        info = J{{"renderer", fullPath ? "Haeon D3D12" : "Haeon D3D11"},
                 {"path", fullPath ? transport->stats() : J{{"backend", backend}}},
                 {"gpu", adapter},
                 {"width", width},
                 {"height", height},
                 {"internal_width", rw},
                 {"internal_height", rh},
                 {"toonOutline", hasInk && !fullPath},
                 {"draw_calls", calls},
                 {"triangles", triangles},
                 {"instances", fullPath ? scene.instanceCount : packed.size()},
                 {"culled", scene.culled},
                 {"batches", scene.draws.size()},
                 {"lights", int(f.display.z)},
                 {"shadow_resolution", resolution},
                 {"rt", rt},
                 {"rayTriangles", rt ? rays.tris.size() : 0},
                 {"rayNodes", rt ? rays.nodes.size() : 0},
                 {"omittedTriangles", rt ? rays.omitted : 0},
                 {"bvhBuilds", rays.rebuilds},
                 {"bvhRefits", rays.refits}};
    }
};
Renderer::Renderer(int width, int height, const string& quality, const string& driver, HWND window)
    : impl(std::make_unique<Impl>(width, height, quality, driver, window)) {
}
Renderer::~Renderer() = default;
void Renderer::releaseScene() {
    impl->rays = Rays{};
    impl->transport.reset();
    impl->selected.clear();
    for (auto& view : impl->rayBuffer)
        view.Reset();
    impl->meshes.clear();
    impl->maps.clear();
    impl->surfaces.clear();
}
void Renderer::draw(const World& w, Scene& scene, bool present, bool measure) {
    impl->render(w, scene, present, measure);
}
J Renderer::metrics() const {
    return impl->info;
}
void Renderer::sync() {
    auto& r = *impl;
    r.ctx->End(r.fence.Get());
    r.ctx->Flush();
    HRESULT hr;
    while ((hr = r.ctx->GetData(r.fence.Get(), nullptr, 0, 0)) == S_FALSE)
        SwitchToThread();
    checkHr(hr, "GPU fence");
}
J Renderer::capture(const fs::path& file) {
    auto& r = *impl;
    if (!r.staging) {
        D3D11_TEXTURE2D_DESC d{};
        r.output.texture->GetDesc(&d);
        d.Usage = D3D11_USAGE_STAGING;
        d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        d.BindFlags = 0;
        d.MiscFlags = 0;
        checkHr(r.device->CreateTexture2D(&d, nullptr, &r.staging), "Readback texture");
    }
    r.ctx->CopyResource(r.staging.Get(), r.output.texture.Get());
    D3D11_MAPPED_SUBRESOURCE mapped{};
    checkHr(r.ctx->Map(r.staging.Get(), 0, D3D11_MAP_READ, 0, &mapped), "Read pixels");
    try {
        savePng(file, r.width, r.height, mapped.pData, mapped.RowPitch);
    } catch (...) {
        r.ctx->Unmap(r.staging.Get(), 0);
        throw;
    }
    r.ctx->Unmap(r.staging.Get(), 0);
    return J{{"png", utf8(file)}, {"width", r.width}, {"height", r.height}};
}
} // namespace hn
