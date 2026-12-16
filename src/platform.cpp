#include "platform.hpp"
#include <wincodec.h>
#include <wrl/client.h>
#include <mmsystem.h>
#include <cstring>
#include <sstream>

namespace hn {
using Microsoft::WRL::ComPtr;
void checkHr(HRESULT hr, const char* purpose) {
    if (FAILED(hr)) {
        std::ostringstream s;
        s << purpose << " (HRESULT 0x" << std::hex << uint32_t(hr) << ")";
        throw std::runtime_error(s.str());
    }
}
std::wstring wide(const string& s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), int(s.size()), nullptr, 0);
    std::wstring r(n, 0);
    MultiByteToWideChar(CP_UTF8, 0, s.data(), int(s.size()), r.data(), n);
    return r;
}
string narrow(const std::wstring& s) {
    int n = WideCharToMultiByte(CP_UTF8, 0, s.data(), int(s.size()), nullptr, 0, nullptr, nullptr);
    string r(n, 0);
    WideCharToMultiByte(CP_UTF8, 0, s.data(), int(s.size()), r.data(), n, nullptr, nullptr);
    return r;
}
fs::path executableFolder() {
    std::wstring buf(32768, L'\0');
    buf.resize(GetModuleFileNameW(nullptr, buf.data(), DWORD(buf.size())));
    return fs::path(buf).parent_path();
}
static ComPtr<IWICImagingFactory> imaging() {
    ComPtr<IWICImagingFactory> factory;
    checkHr(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&factory)),
            "WIC initialization");
    return factory;
}
Pixels decodeImage(const string& bytes) {
    auto wic = imaging();
    ComPtr<IWICStream> stream;
    ComPtr<IWICBitmapDecoder> dec;
    checkHr(wic->CreateStream(&stream), "Image stream");
    checkHr(stream->InitializeFromMemory((BYTE*)bytes.data(), DWORD(bytes.size())), "Image data");
    checkHr(wic->CreateDecoderFromStream(stream.Get(), nullptr, WICDecodeMetadataCacheOnLoad, &dec),
            "Image decoder");
    ComPtr<IWICBitmapFrameDecode> frame;
    checkHr(dec->GetFrame(0, &frame), "Image frame");
    UINT w = 0, h = 0;
    frame->GetSize(&w, &h);
    require(w && h && w <= 16384 && h <= 16384, "Image size out of range");
    ComPtr<IWICFormatConverter> conv;
    checkHr(wic->CreateFormatConverter(&conv), "RGBA converter");
    checkHr(conv->Initialize(frame.Get(), GUID_WICPixelFormat32bppRGBA, WICBitmapDitherTypeNone, nullptr, 0,
                             WICBitmapPaletteTypeCustom),
            "RGBA initialization");
    Pixels p{int(w), int(h), vector<unsigned char>(size_t(w) * h * 4)};
    checkHr(conv->CopyPixels(nullptr, w * 4, UINT(p.data.size()), p.data.data()), "Image decode");
    return p;
}
void savePng(const fs::path& file, int w, int h, const void* pixels, unsigned stride) {
    auto wic = imaging();
    ComPtr<IWICStream> stream;
    checkHr(wic->CreateStream(&stream), "PNG stream");
    checkHr(stream->InitializeFromFilename(file.c_str(), GENERIC_WRITE), "Open PNG");
    ComPtr<IWICBitmapEncoder> enc;
    checkHr(wic->CreateEncoder(GUID_ContainerFormatPng, nullptr, &enc), "PNG codec");
    checkHr(enc->Initialize(stream.Get(), WICBitmapEncoderNoCache), "PNG encoder");
    ComPtr<IWICBitmapFrameEncode> frame;
    checkHr(enc->CreateNewFrame(&frame, nullptr), "PNG frame");
    checkHr(frame->Initialize(nullptr), "PNG header");
    checkHr(frame->SetSize(w, h), "PNG dimensions");
    auto fmt = GUID_WICPixelFormat32bppBGRA;
    checkHr(frame->SetPixelFormat(&fmt), "PNG format");
    require(fmt == GUID_WICPixelFormat32bppBGRA, "BGRA PNG unavailable");
    checkHr(frame->WritePixels(h, stride, stride * h, (BYTE*)pixels), "PNG pixels");
    checkHr(frame->Commit(), "PNG commit");
    checkHr(enc->Commit(), "PNG finalization");
}
Hud::Hud(int w, int h) : width(w), height(h), scale(h / 810.f) {
    dc = CreateCompatibleDC(nullptr);
    BITMAPINFO info{};
    auto& header = info.bmiHeader;
    header.biSize = sizeof(header);
    header.biWidth = w;
    header.biHeight = -h;
    header.biPlanes = 1;
    header.biBitCount = 32;
    bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, (void**)&bits, nullptr, 0);
    require(dc && bitmap && bits, "HUD surface");
    original = SelectObject(dc, bitmap);
    SetBkMode(dc, TRANSPARENT);
}
Hud::~Hud() {
    SelectObject(dc, original);
    DeleteObject(bitmap);
    DeleteDC(dc);
    for (auto& [_, f] : fonts)
        DeleteObject(f);
}
void Hud::print(int x, int y, string label, int size, bool center, bool gold) {
    if (label.empty()) return;
    auto text = wide(label);
    if (!fonts.contains(size))
        fonts[size] =
            CreateFontW(-std::max(10, int(size * scale + .5f)), 0, 0, 0, size >= 17 ? FW_BOLD : FW_MEDIUM,
                        FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                        ANTIALIASED_QUALITY, DEFAULT_PITCH, L"Malgun Gothic");
    auto old = SelectObject(dc, fonts[size]);
    SIZE extent{};
    GetTextExtentPoint32W(dc, text.c_str(), int(text.size()), &extent);
    if (center) x -= extent.cx / 2;
    SetTextColor(dc, gold ? RGB(255, 214, 126) : RGB(255, 247, 225));
    TextOutW(dc, x, y, text.c_str(), int(text.size()));
    SelectObject(dc, old);
}
void Hud::diamond(int x, int y, int r, bool full) {
    int h = int(r * .72f);
    POINT xy[] = {{x, y - r}, {x + h, y}, {x, y + r}, {x - h, y}};
    auto pen = CreatePen(PS_SOLID, std::max(1, int(scale * 1.5f)), RGB(255, 220, 152));
    auto brush = CreateSolidBrush(RGB(255, 211, 89));
    auto a = SelectObject(dc, pen);
    auto b = SelectObject(dc, full ? brush : GetStockObject(HOLLOW_BRUSH));
    Polygon(dc, xy, 4);
    SelectObject(dc, a);
    SelectObject(dc, b);
    DeleteObject(pen);
    DeleteObject(brush);
}
const void* Hud::draw(const World& w) {
    auto& h = w.data.at("hud");
    string msg = w.caption();
    int count = int(w.state.num(h.str("counter", "score")));
    string id = J(A{w.hud, w.won, w.paused, w.objective, w.prompt, msg, count, w.yaw, w.player.feet.json(),
                    w.data.str("revision"), w.data.str("title")})
                    .dump();
    for (auto& target : h.at("targets").items()) {
        auto& e = w.entities.at(target.text());
        if (e.loaded && e.visible) id += e.id;
    }
    if (id == cache) return nullptr;
    cache = id;
    std::memset(bits, 0, size_t(width) * height * 4);
    if (!w.hud) return bits;
    auto u = [&](float a) { return int(a * scale + .5f); };
    int mid = width / 2;
    if (w.won) {
        diamond(mid, height / 2 - u(100), u(17), true);
        print(mid, height / 2 - u(64), h.str("chapter", w.data.str("title")), 18, true, true);
        print(mid, height / 2 - u(22), h.str("ending", "COMPLETE"), 40, true);
        if (w.data.has("gallery")) print(mid, height / 2 + u(28), msg, 21, true, true);
        print(mid, height / 2 + u(65), "R     /     다시 시작", 16, true);
    } else {
        print(u(47), u(31), h.str("chapter", w.data.str("title")), 17, false, true);
        print(u(46), u(59), w.objective, 25);
        for (int i = 0; i < h.integer("count"); i++)
            diamond(u(54 + 28.f * i), u(114), u(9), i < count);
        if (h.yes("compass", true)) {
            for (int i = 0; i < 24; i++) {
                float a = std::remainder(i * pi / 12 + w.yaw * rad, tau);
                if (fabsf(a) > .63f) continue;
                int x = mid + u(a * 313);
                if (i % 6 == 0)
                    print(x, u(39), string(1, "NESW"[i / 6]), 14, true);
                else {
                    RECT rr{x, u(44), x + u(2), u(50)};
                    FillRect(dc, &rr, HBRUSH(GetStockObject(WHITE_BRUSH)));
                }
            }
            for (auto& target : h.at("targets").items()) {
                auto& e = w.entities.at(target.text());
                if (!e.visible || !e.loaded) continue;
                auto dir = e.pos - w.player.feet;
                float a = std::remainder(atan2f(dir.x, -dir.z) + w.yaw * rad, tau);
                diamond(mid + u(std::clamp(a, -.7f, .7f) * 313), u(30), u(6), true);
            }
        }
        if (!w.shot.has("sequence") && h.yes("reticle", true)) {
            int r = std::max(2, u(2.4f));
            Ellipse(dc, mid - r, height / 2 - r, mid + r + 1, height / 2 + r + 1);
        }
        print(u(46), height - u(54),
              h.str("help", "WASD   이동       SHIFT   달리기       SPACE   점프       E   상호작용"), 15);
        print(width - u(152), height - u(54), h.str("location"), 15, true);
        if (!w.prompt.empty())
            print(mid, height / 2 + u(50), (w.data.has("gallery") ? "" : "[ E ]   ") + w.prompt, 19, true);
        if (!msg.empty()) print(mid, height - u(149), msg, 21, true, true);
        if (w.paused) print(mid, height / 2 - u(72), "P   /   일시 정지", 25, true);
    }
    GdiFlush();
    // Convert text coverage and a restrained edge fade into premultiplied BGRA.
    for (int y = 0; y < height; y++) {
        float edge = sat(1 - std::min(y, height - 1 - y) / (180 * scale));
        int a = w.won ? 126 : int(166 * edge * edge);
        for (int x = 0; x < width; x++) {
            uint32_t& p = bits[y * width + x];
            int lum = int(std::max({p & 255u, (p >> 8) & 255u, (p >> 16) & 255u}));
            p = (p & 0xffffffu) | (uint32_t(lum + a * (255 - lum) / 255) << 24);
        }
    }
    return bits;
}

struct Sound::Mixer {
    static constexpr int frames = 1024;
    struct Clip {
        int rate = 0, channels = 0;
        vector<int16_t> samples;
    };
    struct Voice {
        AudioEvent event;
        double cursor = 0;
    };
    std::map<string, Clip> clips;
    vector<Voice> voices;
    HWAVEOUT out = nullptr;
    WAVEHDR headers[4]{};
    int16_t buffers[4][frames * 2]{};
    Mixer() {
        WAVEFORMATEX fmt{WAVE_FORMAT_PCM, 2, 44100, 44100 * 4, 4, 16, 0};
        if (waveOutOpen(&out, WAVE_MAPPER, &fmt, 0, 0, CALLBACK_NULL) != MMSYSERR_NOERROR) {
            out = nullptr;
            return;
        }
        for (int i = 0; i < 4; i++) {
            auto& h = headers[i];
            h.lpData = (LPSTR)buffers[i];
            h.dwBufferLength = sizeof(buffers[i]);
            waveOutPrepareHeader(out, &h, sizeof(h));
        }
    }
    ~Mixer() {
        if (out) {
            waveOutReset(out);
            for (auto& h : headers)
                waveOutUnprepareHeader(out, &h, sizeof(h));
            waveOutClose(out);
        }
    }
    void load(const World& w, const string& key) {
        if (clips.contains(key)) return;
        auto bytes = bytesOf(w.asset(key));
        require(bytes.size() > 36 && bytes.substr(0, 4) == "RIFF" && bytes.substr(8, 4) == "WAVE",
                "Invalid WAV");
        Clip c;
        auto u16 = [&](size_t i) {
            uint16_t v;
            memcpy(&v, &bytes[i], 2);
            return v;
        };
        auto u32 = [&](size_t i) {
            uint32_t v;
            memcpy(&v, &bytes[i], 4);
            return v;
        };
        for (size_t k = 12; k + 8 <= bytes.size();) {
            string id = bytes.substr(k, 4);
            size_t n = u32(k + 4);
            k += 8;
            require(n <= bytes.size() - k, "Short WAV chunk");
            if (id == "fmt " && n >= 16) {
                require(u16(k) == 1 && u16(k + 14) == 16, "Use PCM16 WAV");
                c.channels = u16(k + 2);
                c.rate = int(u32(k + 4));
            } else if (id == "data") {
                c.samples.resize(n / 2);
                memcpy(c.samples.data(), bytes.data() + k, n / 2 * 2);
            }
            k += n + (n & 1);
        }
        require(c.rate > 0 && (c.channels == 1 || c.channels == 2) && c.samples.size() >= size_t(c.channels),
                "Empty WAV");
        clips[key] = std::move(c);
    }
    void update(World& w) {
        if (!out) return;
        for (auto& snd : w.sounds) {
            load(w, snd.asset);
            voices.push_back({snd, 0});
        }
        for (int j = 0; j < 4; j++) {
            auto& h = headers[j];
            if (h.dwFlags & WHDR_INQUEUE) continue;
            float buf[frames * 2]{};
            auto view = w.camera();
            for (auto it = voices.begin(); it != voices.end();) {
                auto& e = it->event;
                auto& clip = clips.at(e.asset);
                float gain = powf(10.f, e.db * .05f), pan = 0;
                if (!e.entity.empty()) {
                    auto& source = w.entity(e.entity);
                    if (!source.loaded) {
                        it = voices.erase(it);
                        continue;
                    }
                    V d = source.pos - view.eye;
                    gain *= source.visible ? sat(1 - d.len() / e.range) : 0;
                    pan = dot(d.unit(), view.horizontal);
                }
                auto total = clip.samples.size() / clip.channels;
                for (int i = 0; i < frames && !w.paused; i++) {
                    if (it->cursor >= total) {
                        if (!e.loop) break;
                        it->cursor = fmod(it->cursor, double(total));
                    }
                    size_t sample = size_t(it->cursor) * clip.channels;
                    buf[2 * i] += gain * clip.samples[sample] * sqrtf(sat((1 - pan) * .5f));
                    buf[2 * i + 1] +=
                        gain * clip.samples[sample + clip.channels - 1] * sqrtf(sat((1 + pan) * .5f));
                    it->cursor += clip.rate / 44100.0;
                }
                if (it->cursor >= total && !e.loop)
                    it = voices.erase(it);
                else
                    ++it;
            }
            for (int i = 0; i < frames * 2; i++)
                buffers[j][i] = int16_t(std::clamp(buf[i], -32767.f, 32767.f));
            waveOutWrite(out, &h, sizeof(h));
        }
    }
};
Sound::Sound(bool enabled) {
    if (enabled) mixer = std::make_unique<Mixer>();
}
Sound::~Sound() = default;
void Sound::update(World& w) {
    if (mixer) mixer->update(w);
    w.sounds.clear();
}
void Sound::clear() {
    if (mixer) {
        mixer->voices.clear();
        mixer->clips.clear();
    }
}

Window::Window(int w, int h, const string& title, bool grab) {
    auto module = GetModuleHandleW(nullptr);
    WNDCLASSW wc{};
    wc.hInstance = module;
    wc.lpfnWndProc = procedure;
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.lpszClassName = L"HaeonNative";
    RegisterClassW(&wc);
    DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
    RECT rect{0, 0, w, h};
    AdjustWindowRect(&rect, style, FALSE);
    handle = CreateWindowExW(0, wc.lpszClassName, wide(title).c_str(), style, CW_USEDEFAULT, CW_USEDEFAULT,
                             rect.right - rect.left, rect.bottom - rect.top, nullptr, nullptr, module, this);
    require(handle != nullptr, "Create window failed");
    RAWINPUTDEVICE raw{1, 2, 0, handle};
    RegisterRawInputDevices(&raw, 1, sizeof(raw));
    ShowWindow(handle, SW_SHOW);
    UpdateWindow(handle);
    if (grab) lock(true);
}
Window::~Window() {
    lock(false);
    if (handle) DestroyWindow(handle);
}
void Window::lock(bool yes) {
    if (locked == yes) return;
    locked = yes;
    if (yes) {
        RECT r;
        GetClientRect(handle, &r);
        MapWindowPoints(handle, nullptr, (POINT*)&r, 2);
        ClipCursor(&r);
        ShowCursor(FALSE);
    } else {
        ClipCursor(nullptr);
        ShowCursor(TRUE);
    }
    dx = dy = 0;
}
LRESULT CALLBACK Window::procedure(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    auto self = reinterpret_cast<Window*>(GetWindowLongPtrW(hwnd, GWLP_USERDATA));
    if (msg == WM_NCCREATE) {
        self = (Window*)((CREATESTRUCTW*)lp)->lpCreateParams;
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, LONG_PTR(self));
    }
    if (self) switch (msg) {
        case WM_CLOSE:
            self->open = false;
            return 0;
        case WM_KILLFOCUS:
            self->focus = false;
            self->lock(false);
            memset(self->held, 0, sizeof(self->held));
            return 0;
        case WM_SETFOCUS:
            self->focus = true;
            return 0;
        case WM_LBUTTONDOWN:
            self->edge[VK_LBUTTON] = true;
            self->lock(true);
            return 0;
        case WM_KEYDOWN:
            if (wp < 256 && !self->held[wp]) {
                self->held[wp] = self->edge[wp] = true;
                if (wp == VK_ESCAPE) {
                    if (self->locked)
                        self->lock(false);
                    else
                        self->open = false;
                }
            }
            return 0;
        case WM_KEYUP:
            if (wp < 256) self->held[wp] = false;
            return 0;
        case WM_INPUT:
            if (self->locked && self->focus) {
                RAWINPUT in{};
                UINT n = sizeof(in);
                if (GetRawInputData((HRAWINPUT)lp, RID_INPUT, &in, &n, sizeof(RAWINPUTHEADER)) != UINT(-1) &&
                    in.header.dwType == RIM_TYPEMOUSE) {
                    self->dx += in.data.mouse.lLastX;
                    self->dy += in.data.mouse.lLastY;
                }
            }
            break;
        }
    return DefWindowProcW(hwnd, msg, wp, lp);
}
void Window::pump() {
    MSG msg;
    while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
}
bool Window::pressed(int key) {
    bool value = edge[key];
    edge[key] = false;
    return value;
}
Input Window::readInput(World& w) {
    w.yaw = std::remainder(w.yaw - dx * .124f, 360.f);
    w.pitch = std::clamp(w.pitch - dy * .124f, -89.f, 89.f);
    dx = dy = 0;
    Input keys{float(held['D'] - held['A']), float(held['W'] - held['S']), held[VK_SHIFT], pressed(VK_SPACE),
               pressed('E')};
    if (pressed(VK_LBUTTON) && w.data.has("gallery")) keys.use = true;
    for (auto& [letter, action] : w.data.at("bindings").fields())
        if (letter.size() == 1 && pressed((unsigned char)letter[0])) keys.buttons.push_back(letter);
    return keys;
}
} // namespace hn
