#include "renderer.hpp"
#include "pathgpu.hpp"
#include "pathmaps.hpp"
#include <windows.h>
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstring>
#include "PathHardware.h"
#include "PathFilter.h"
#include "PathSoftware.h"
namespace hn {
using Microsoft::WRL::ComPtr;
namespace {
using Resource = ComPtr<ID3D12Resource>;
struct Caps {
    int tier = 0, sm = 0;
    explicit Caps(ID3D12Device* device) {
        if (!device) return;
        D3D12_FEATURE_DATA_D3D12_OPTIONS5 opt{};
        if (SUCCEEDED(device->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS5, &opt, sizeof(opt))))
            tier = int(opt.RaytracingTier);
        for (int x = 0x67; x >= 0x60; x--) {
            D3D12_FEATURE_DATA_SHADER_MODEL m{D3D_SHADER_MODEL(x)};
            if (SUCCEEDED(device->CheckFeatureSupport(D3D12_FEATURE_SHADER_MODEL, &m, sizeof(m)))) {
                sm = int(m.HighestShaderModel);
                break;
            }
        }
    }
    bool dxr() const { return tier >= int(D3D12_RAYTRACING_TIER_1_1) && sm >= 0x65; }
};
struct Shared {
    HANDLE handle = nullptr;
    Shared(ID3D12Device* device, ID3D12DeviceChild* item) {
        checkHr(device->CreateSharedHandle(item, nullptr, GENERIC_ALL, nullptr, &handle),
                "Share D3D12 resource");
    }
    ~Shared() {
        if (handle) CloseHandle(handle);
    }
};
D3D12_HEAP_PROPERTIES heap(D3D12_HEAP_TYPE type) {
    D3D12_HEAP_PROPERTIES h{};
    h.Type = type;
    h.CreationNodeMask = h.VisibleNodeMask = 1;
    return h;
}
} // namespace
J gpuReport() {
    ComPtr<IDXGIFactory1> factory;
    checkHr(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "Enumerate adapters");
    J adapters = J::list();
    for (UINT i = 0;; ++i) {
        ComPtr<IDXGIAdapter1> gpu;
        HRESULT hr = factory->EnumAdapters1(i, &gpu);
        if (hr == DXGI_ERROR_NOT_FOUND) break;
        checkHr(hr, "Read adapter");
        DXGI_ADAPTER_DESC1 desc{};
        gpu->GetDesc1(&desc);
        ComPtr<ID3D12Device> dev;
        D3D12CreateDevice(gpu.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&dev));
        Caps caps(dev.Get());
        adapters.push(J{{"name", narrow(desc.Description)},
                        {"index", i},
                        {"dedicatedMiB", size_t(desc.DedicatedVideoMemory >> 20)},
                        {"software", bool(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)},
                        {"d3d12", bool(dev)},
                        {"shaderModel", std::to_string(caps.sm / 16) + "." + std::to_string(caps.sm % 16)},
                        {"rayTier", caps.tier == 11   ? "1.1"
                                    : caps.tier == 10 ? "1.0"
                                                      : "none"},
                        {"inlineDXR", caps.dxr()},
                        {"compute", caps.sm >= 0x60}});
    }
    return J{{"ok", true}, {"adapters", adapters}};
}

struct GpuPath::Impl {
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline, filter;
    Resource guide, temporary;
    Resource imageTable, texels, stagingPixels;
    UINT mapCount = 0, mipCount = 0, mapBytes = 0, reduced = 0, textureBudget = 0;
    size_t surfaceCount = 0;
    bool hasAlpha = false;
    int passes = 0, bounceCount = 0, limit = 0;
    ComPtr<ID3D12DescriptorHeap> views;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D11DeviceContext4> context;
    ComPtr<ID3D11Texture2D> sharedImage;
    ComPtr<ID3D11Fence> interop;
    ComPtr<ID3D12Device5> rtDevice;
    ComPtr<ID3D12GraphicsCommandList4> rtList;
    Resource texture, history, constants, vertices, instances, triangles, normals, nodes, bottom, top, scratch;
    UINT64 last = 0;
    UINT width, height;
    bool hardware = false;
    unsigned count = 0, dispatches = 0, builds = 0;
    vector<unsigned char> previous;
    Resource buffer(UINT64 size, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state,
                    D3D12_RESOURCE_FLAGS flags = D3D12_RESOURCE_FLAG_NONE) {
        auto props = heap(type);
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Width = size;
        desc.Height = 1;
        desc.DepthOrArraySize = 1;
        desc.MipLevels = 1;
        desc.SampleDesc.Count = 1;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        desc.Flags = flags;
        Resource b;
        checkHr(device->CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr,
                                                IID_PPV_ARGS(&b)),
                "Path buffer");
        return b;
    }
    void upload(Resource& out, const void* data, size_t bytes) {
        if (!out || out->GetDesc().Width < bytes)
            out =
                buffer((bytes + 255) & ~size_t(255), D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        void* dest = nullptr;
        D3D12_RANGE range{0, 0};
        checkHr(out->Map(0, &range, &dest), "Upload ray data");
        std::memcpy(dest, data, bytes);
        out->Unmap(0, nullptr);
    }
    void wait() {
        if (!last || fence->GetCompletedValue() >= last) return;
        HANDLE event = CreateEvent(nullptr, FALSE, FALSE, nullptr);
        require(event != nullptr, "Create D3D12 event");
        HRESULT hr = fence->SetEventOnCompletion(last, event);
        DWORD result = FAILED(hr) ? WAIT_FAILED : WaitForSingleObject(event, 30000);
        CloseHandle(event);
        require(result == WAIT_OBJECT_0, "D3D12 frame timeout");
        checkHr(device->GetDeviceRemovedReason(), "D3D12 device lost");
    }
    ~Impl() {
        try {
            wait();
        } catch (...) {
        }
    }
    Impl(ID3D11Device* raster, ID3D11DeviceContext* ctx, int w, int h, const string& mode)
        : width(w), height(h) {
        ComPtr<IDXGIDevice> dx;
        ComPtr<IDXGIAdapter> gpu;
        checkHr(raster->QueryInterface(IID_PPV_ARGS(&dx)), "Get D3D11 adapter");
        checkHr(dx->GetAdapter(&gpu), "Current GPU");
        checkHr(D3D12CreateDevice(gpu.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)),
                "D3D12 initialization");
        Caps caps(device.Get());
        require(caps.sm >= 0x60, "GPU does not support Shader Model 6.0");
        require(mode != "dxr" || caps.dxr(), "DXR 1.1 not available on this adapter. Use compute or d3d11.");
        hardware = mode != "compute" && caps.dxr();
        D3D12_COMMAND_QUEUE_DESC q{};
        q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        checkHr(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)), "Create graphics queue");
        checkHr(device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)), "Create command allocator");
        checkHr(device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)),
                "Create ray list");
        checkHr(list->Close(), "Close ray list");
        if (hardware) {
            checkHr(device.As(&rtDevice), "DXR device");
            checkHr(list.As(&rtList), "DXR command list");
        }
        D3D12_ROOT_PARAMETER params[11]{};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_CBV;
        for (UINT i = 1; i <= 3; i++) {
            params[i].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV;
            params[i].Descriptor.ShaderRegister = i - 1;
        }
        D3D12_DESCRIPTOR_RANGE range{D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 0};
        params[4].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[4].DescriptorTable = {1, &range};
        params[5].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        params[5].Descriptor.ShaderRegister = 1;
        D3D12_ROOT_SIGNATURE_DESC sig{};
        for (UINT i = 6; i < 8; ++i) {
            params[i].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
            params[i].Descriptor.ShaderRegister = i - 4;
        }
        params[8].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[8].Constants = {1, 0, 2};
        for (UINT k = 9; k <= 10; k++) {
            params[k].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV;
            params[k].Descriptor.ShaderRegister = k - 6;
        }
        sig.NumParameters = 11;
        sig.pParameters = params;
        ComPtr<ID3DBlob> code, errors;
        checkHr(D3D12SerializeRootSignature(&sig, D3D_ROOT_SIGNATURE_VERSION_1, &code, &errors),
                "Serialize path signature");
        checkHr(device->CreateRootSignature(0, code->GetBufferPointer(), code->GetBufferSize(),
                                            IID_PPV_ARGS(&root)),
                "Create path signature");
        D3D12_COMPUTE_PIPELINE_STATE_DESC cs{};
        cs.pRootSignature = root.Get();
        cs.CS = hardware ? D3D12_SHADER_BYTECODE{code_PathHardware, sizeof(code_PathHardware)}
                         : D3D12_SHADER_BYTECODE{code_PathSoftware, sizeof(code_PathSoftware)};
        checkHr(device->CreateComputePipelineState(&cs, IID_PPV_ARGS(&pipeline)), "Create path pipeline");
        cs.CS = {code_PathFilter, sizeof(code_PathFilter)};
        checkHr(device->CreateComputePipelineState(&cs, IID_PPV_ARGS(&filter)), "Create denoising pipeline");
        D3D12_DESCRIPTOR_HEAP_DESC hd{};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 1;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        checkHr(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&views)), "Create UAV heap");
        auto props = heap(D3D12_HEAP_TYPE_DEFAULT);
        D3D12_RESOURCE_DESC image{};
        image.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        image.Width = width;
        image.Height = height;
        image.DepthOrArraySize = image.MipLevels = 1;
        image.SampleDesc.Count = 1;
        image.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
        image.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS | D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET |
                      D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
        checkHr(device->CreateCommittedResource(&props, D3D12_HEAP_FLAG_SHARED, &image,
                                                D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&texture)),
                "Create shared HDR image");
        device->CreateUnorderedAccessView(texture.Get(), nullptr, nullptr,
                                          views->GetCPUDescriptorHandleForHeapStart());
        history = buffer(UINT64(width) * height * 16, D3D12_HEAP_TYPE_DEFAULT,
                         D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        guide = buffer(UINT64(width) * height * 16, D3D12_HEAP_TYPE_DEFAULT,
                       D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        temporary = buffer(UINT64(width) * height * 16, D3D12_HEAP_TYPE_DEFAULT,
                           D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        checkHr(device->CreateFence(0, D3D12_FENCE_FLAG_SHARED, IID_PPV_ARGS(&fence)), "Create interop fence");
        ComPtr<ID3D11Device5> raster5;
        checkHr(raster->QueryInterface(IID_PPV_ARGS(&raster5)), "D3D11.4 interop device");
        checkHr(ctx->QueryInterface(IID_PPV_ARGS(&context)), "D3D11.4 interop context");
        Shared imageHandle(device.Get(), texture.Get()), syncHandle(device.Get(), fence.Get());
        checkHr(raster5->OpenSharedResource1(imageHandle.handle, IID_PPV_ARGS(&sharedImage)),
                "Import HDR texture");
        checkHr(raster5->OpenSharedFence(syncHandle.handle, IID_PPV_ARGS(&interop)), "Import shared fence");
    }

    void barrier(ID3D12Resource* item) {
        D3D12_RESOURCE_BARRIER b{};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV;
        b.UAV.pResource = item;
        list->ResourceBarrier(1, &b);
    }
    void build(const Rays& rays) {
        // The DXR primitive id matches the BVH-reordered triangle array.
        vector<V> positions;
        positions.reserve(rays.tris.size() * 3);
        for (auto& t : rays.tris) {
            positions.push_back(t.a.xyz());
            positions.push_back(t.a.xyz() + t.e.xyz());
            positions.push_back(t.a.xyz() + t.f.xyz());
        }
        upload(vertices, positions.data(), positions.size() * sizeof(V));
        D3D12_RAYTRACING_GEOMETRY_DESC geom{};
        geom.Type = D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES;
        geom.Triangles.VertexBuffer = {vertices->GetGPUVirtualAddress(), sizeof(V)};
        geom.Triangles.VertexCount = UINT(positions.size());
        geom.Triangles.VertexFormat = DXGI_FORMAT_R32G32B32_FLOAT;
        D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_INPUTS blas{}, tlas{};
        blas.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL;
        blas.NumDescs = 1;
        blas.pGeometryDescs = &geom;
        blas.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_TRACE;
        tlas.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL;
        tlas.NumDescs = 1;
        D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO low{}, high{};
        rtDevice->GetRaytracingAccelerationStructurePrebuildInfo(&blas, &low);
        rtDevice->GetRaytracingAccelerationStructurePrebuildInfo(&tlas, &high);
        auto ensure = [&](Resource& out, UINT64 bytes, D3D12_RESOURCE_STATES state) {
            require(bytes > 0, "Invalid acceleration structure");
            if (!out || out->GetDesc().Width < bytes)
                out = buffer(bytes, D3D12_HEAP_TYPE_DEFAULT, state, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        };
        ensure(bottom, low.ResultDataMaxSizeInBytes, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE);
        ensure(top, high.ResultDataMaxSizeInBytes, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE);
        ensure(scratch, std::max(low.ScratchDataSizeInBytes, high.ScratchDataSizeInBytes),
               D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        D3D12_RAYTRACING_INSTANCE_DESC instance{};
        instance.Transform[0][0] = instance.Transform[1][1] = instance.Transform[2][2] = 1;
        instance.InstanceMask = 255;
        instance.AccelerationStructure = bottom->GetGPUVirtualAddress();
        upload(instances, &instance, sizeof(instance));
        tlas.InstanceDescs = instances->GetGPUVirtualAddress();
        D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_DESC build{};
        build.Inputs = blas;
        build.ScratchAccelerationStructureData = scratch->GetGPUVirtualAddress();
        build.DestAccelerationStructureData = bottom->GetGPUVirtualAddress();
        rtList->BuildRaytracingAccelerationStructure(&build, 0, nullptr);
        barrier(nullptr);
        build.Inputs = tlas;
        build.DestAccelerationStructureData = top->GetGPUVirtualAddress();
        rtList->BuildRaytracingAccelerationStructure(&build, 0, nullptr);
        barrier(top.Get());
        ++builds;
    }
    // Image storage is scene-local. Keep the upload alive until the queue
    // has copied it to GPU-local memory, including on discrete adapters.
    void bindMaps(const World& world, const Scene& scene, UINT budget) {
        PathMaps maps(world, scene, budget);
        Resource table, uploadPixels;
        upload(table, maps.table.data(), maps.table.size() * sizeof(PathMaps::Row));
        auto bytes = maps.pixels.size() * 4;
        upload(uploadPixels, maps.pixels.data(), bytes);
        Resource local = buffer(bytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_COPY_DEST);
        list->CopyBufferRegion(local.Get(), 0, uploadPixels.Get(), 0, bytes);
        D3D12_RESOURCE_BARRIER barrier{};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = {local.Get(), 0, D3D12_RESOURCE_STATE_COPY_DEST,
                              D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE};
        list->ResourceBarrier(1, &barrier);
        imageTable = table;
        texels = local;
        stagingPixels = uploadPixels;
        textureBudget = budget;
        surfaceCount = scene.materials.size();
        mapCount = maps.count;
        mapBytes = mapCount ? UINT(bytes) : 0;
        mipCount = maps.levels;
        reduced = maps.reduced;
        hasAlpha = maps.alpha;
    }

    void draw(const World& world, const Scene& scene, const Rays& rays, const void* view, size_t bytes,
              bool changed, int depth, int samples, int denoise, ID3D11Texture2D* destination) {
        require(!rays.tris.empty() && rays.tris.size() == rays.normals.size(),
                "No ray geometry within the current range and triangle budget");
        require(bytes == 1040 && depth >= 0 && depth <= 6 && samples >= 1 && samples <= 4096,
                "Invalid path parameters");
        wait();
        stagingPixels.Reset();
        UINT budget = world.settings().integer("rayTextureMB", 256);
        bool needMaps = !texels || textureBudget != budget || surfaceCount != scene.materials.size();
        if (needMaps) count = 0;
        auto first = static_cast<const unsigned char*>(view);
        vector<unsigned char> frame(first, first + bytes);
        std::fill(frame.begin() + 12, frame.begin() + 16, 0); // time alone does not change a static scene
        UINT extras[] = {width, height, UINT(depth), 0};
        frame.resize(bytes + sizeof(extras));
        memcpy(frame.data() + bytes, extras, sizeof(extras));
        if (changed || previous != frame || !triangles) count = 0;
        require(denoise >= 0 && denoise <= 2, "Invalid filter count");
        if (passes != denoise || limit != samples) count = 0;
        passes = denoise;
        bounceCount = depth;
        limit = samples;
        previous = frame;
        if (count < UINT(samples)) {
            memcpy(frame.data() + bytes + 12, &count, 4);
            upload(constants, frame.data(), frame.size());
            checkHr(allocator->Reset(), "Reset path allocator");
            checkHr(list->Reset(allocator.Get(), pipeline.Get()), "Reset path list");
            if (needMaps) bindMaps(world, scene, budget);
            if (changed || !triangles) {
                upload(triangles, rays.tris.data(), rays.tris.size() * sizeof(RayTri));
                upload(normals, rays.normals.data(), rays.normals.size() * sizeof(SurfaceNormals));
                if (hardware)
                    build(rays);
                else
                    upload(nodes, rays.nodes.data(), rays.nodes.size() * sizeof(RayNode));
            }
            list->SetComputeRootSignature(root.Get());
            ID3D12DescriptorHeap* heaps[] = {views.Get()};
            list->SetDescriptorHeaps(1, heaps);
            list->SetComputeRootConstantBufferView(0, constants->GetGPUVirtualAddress());
            list->SetComputeRootShaderResourceView(1, triangles->GetGPUVirtualAddress());
            list->SetComputeRootShaderResourceView(2, normals->GetGPUVirtualAddress());
            list->SetComputeRootShaderResourceView(3, (hardware ? top : nodes)->GetGPUVirtualAddress());
            list->SetComputeRootShaderResourceView(9, imageTable->GetGPUVirtualAddress());
            list->SetComputeRootShaderResourceView(10, texels->GetGPUVirtualAddress());
            list->SetComputeRootDescriptorTable(4, views->GetGPUDescriptorHandleForHeapStart());
            list->SetComputeRootUnorderedAccessView(5, history->GetGPUVirtualAddress());
            list->SetComputeRootUnorderedAccessView(6, guide->GetGPUVirtualAddress());
            list->SetComputeRootUnorderedAccessView(7, temporary->GetGPUVirtualAddress());
            D3D12_RESOURCE_BARRIER transition{};
            transition.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            transition.Transition = {texture.Get(), 0, D3D12_RESOURCE_STATE_COMMON,
                                     D3D12_RESOURCE_STATE_UNORDERED_ACCESS};
            list->ResourceBarrier(1, &transition);
            list->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
            barrier(nullptr);
            if (passes) list->SetPipelineState(filter.Get());
            for (int i = 0; i < passes; ++i) {
                UINT args[] = {1u << i, UINT(passes)};
                list->SetComputeRoot32BitConstants(8, 2, args, 0);
                list->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
                barrier(nullptr);
            }
            std::swap(transition.Transition.StateBefore, transition.Transition.StateAfter);
            list->ResourceBarrier(1, &transition);
            checkHr(list->Close(), "Submit path list");
            ID3D12CommandList* lists[] = {list.Get()};
            queue->ExecuteCommandLists(1, lists);
            checkHr(queue->Signal(fence.Get(), last + 1), "Signal path frame");
            ++last;
            checkHr(context->Wait(interop.Get(), last), "Wait for path frame");
            ++count;
            ++dispatches;
        }
        context->CopyResource(destination, sharedImage.Get());
        checkHr(context->Signal(interop.Get(), last + 1), "Signal HDR read complete");
        ++last;
        context->Flush();
    }
};
GpuPath::GpuPath(ID3D11Device* d, ID3D11DeviceContext* ctx, int w, int h, const string& mode)
    : impl(std::make_unique<Impl>(d, ctx, w, h, mode)) {
}
GpuPath::~GpuPath() = default;
void GpuPath::draw(const World& world, const Scene& scene, const Rays& rays, const void* frame, size_t bytes,
                   bool changed, int depth, int samples, int denoise, ID3D11Texture2D* dest) {
    impl->draw(world, scene, rays, frame, bytes, changed, depth, samples, denoise, dest);
}
void GpuPath::restartIfFull() {
    if (impl->count >= UINT(impl->limit)) impl->count = 0;
}
J GpuPath::stats() const {
    return J{{"backend", impl->hardware ? "dxr" : "compute"},
             {"samples", impl->count},
             {"dispatches", impl->dispatches},
             {"bounces", impl->bounceCount},
             {"denoise", impl->passes},
             {"maps", impl->mapCount},
             {"textureBytes", impl->mapBytes},
             {"textureMB", impl->textureBudget},
             {"mipLevels", impl->mipCount},
             {"reducedMaps", impl->reduced},
             {"alphaTest", impl->hasAlpha},
             {"dxrBuilds", impl->builds}};
}
} // namespace hn
