#include "platform.hpp"
#include "afterglow.hpp"
#include <wincodec.h>
#include <wrl/client.h>
#include <mmsystem.h>
#include <xinput.h>
#pragma comment(lib, "xinput9_1_0.lib")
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
// Race instruments are drawn at the output resolution, independent of scene supersampling.
const void* Hud::race(const World& w) {
    const auto& s = w.state;
    const auto& route = w.course;
    auto phase = s.str("phase");
    bool ready = phase == "ready", summary = w.won;
    float W = width / scale, mid = W * .5f;
    const COLORREF snow = RGB(248, 251, 253), aqua = RGB(103, 255, 214), yellow = RGB(238, 255, 94),
                   coal = RGB(13, 20, 27), red = RGB(255, 80, 52);
    auto x = [&](float v) { return LONG(roundf(v * scale)); };
    auto text = [&](float left, float top, const string& str, int px, COLORREF tint, int alignment = 0,
                    bool italic = false) {
        int k = px + 1000 + (italic ? 500 : 0);
        if (!fonts.contains(k))
            fonts[k] = CreateFontW(-std::max(10L, x(float(px))), 0, 0, 0, px >= 18 ? 800 : 600, italic, FALSE,
                                   FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                                   ANTIALIASED_QUALITY, DEFAULT_PITCH, L"Bahnschrift");
        auto old = SelectObject(dc, fonts[k]);
        auto label = wide(str);
        SIZE b{};
        GetTextExtentPoint32W(dc, label.c_str(), int(label.size()), &b);
        int p = x(left) - alignment * b.cx / 2;
        if (tint != coal) {
            SetTextColor(dc, RGB(3, 8, 12));
            TextOutW(dc, p + 1, x(top) + 2, label.c_str(), int(label.size()));
        }
        SetTextColor(dc, tint);
        TextOutW(dc, p, x(top), label.c_str(), int(label.size()));
        SelectObject(dc, old);
    };
    auto block = [&](float l, float t, float r, float b, COLORREF tint, float slant = 0) {
        POINT pts[] = {{x(l + slant), x(t)}, {x(r + slant), x(t)}, {x(r), x(b)}, {x(l), x(b)}};
        auto brush = CreateSolidBrush(tint);
        auto a = SelectObject(dc, brush), q = SelectObject(dc, GetStockObject(NULL_PEN));
        Polygon(dc, pts, 4);
        SelectObject(dc, a);
        SelectObject(dc, q);
        DeleteObject(brush);
    };
    auto path = [&](vector<POINT>& xy, COLORREF c, float size) {
        auto pen = CreatePen(PS_SOLID, std::max(1L, x(size)), c);
        auto a = SelectObject(dc, pen);
        Polyline(dc, xy.data(), int(xy.size()));
        SelectObject(dc, a);
        DeleteObject(pen);
    };
    auto clock = [](int ticks) {
        if (!ticks) return string("--:--.---");
        auto ms = ticks * 1000LL / 60;
        return std::to_string(ms / 60000) + ":" + std::to_string(100 + ms / 1000 % 60).substr(1) + "." +
               std::to_string(1000 + ms % 1000).substr(1);
    };
#include "shift_hud.inl"
    int laps = w.data.at("circuit").integer("laps");
    if (ready || summary) {
        for (int j = 0; j < 3; j++)
            block(67 + j * 15, 69, 76 + j * 15, 94, j == 2 ? yellow : aqua, 11);
        text(129, 73, "H A E O N     /     M O T O R S P O R T", 15, snow);
        if (ready) {
            text(63, 219, "01      /      SOLO TIME ATTACK", 18, aqua);
            text(61, 238, "N A R A E", 40, aqua, 0, true);
            text(51, 276, "HORIZON", 87, snow, 0, true);
            text(66, 376, "C O S T A    V E L A", 30, snow);
            text(68, 433, "VENTO GT       /       1.90 KM       /       " + std::to_string(laps) + " LAPS", 17,
                 snow);
            block(63, 512, 297, 572, yellow, 14);
            text(182, 530, "W    /    DRIVE     >>", 22, coal, 1, true);
            text(66, 601, "G    /    WATCH DEMO", 15, snow);
            text(67, 748,
                 "W S   THROTTLE / BRAKE      A D   STEER      SPACE   DRIFT    N   NITRO      C   CAMERA      "
                 "E   RECOVER",
                 15, snow);
        } else {
            text(61, 186, s.yes("demo") ? "DEMO     /     COSTA VELA" : "COSTA VELA     /     TIME ATTACK", 18,
                 aqua);
            text(57, 219, "FINISH", 89, snow, 0, true);
            text(68, 344, "TOTAL    " + clock(s.integer("elapsed")), 36, snow);
            for (int i = 0; i < std::min(5, laps); i++) {
                int t = s.integer("lap" + std::to_string(i + 1));
                text(70, 420 + 43.f * i,
                     "0" + std::to_string(i + 1) + "       " + clock(t) +
                         (t == s.integer("best") ? "     BEST" : ""),
                     23, t == s.integer("best") ? yellow : snow);
            }
            text(69, 707, "R     /     RACE AGAIN", 22, aqua);
        }
    } else {
        block(44, 38, 49, 116, aqua, 8);
        text(71, 37, "L A P", 15, aqua);
        text(68, 57, "0" + std::to_string(s.integer("lap")), 55, snow, 0, true);
        text(141, 82, "/  0" + std::to_string(laps), 22, snow, 0, true);
        text(66, 127, "COSTA  VELA", 15, snow);
        text(W - 46, 34, clock(s.integer("current")), 39, snow, 2, true);
        text(W - 46, 85, "BEST     " + clock(s.integer("best")), 18, aqua, 2);
        text(W - 46, 112, "TOTAL    " + clock(s.integer("elapsed")), 16, snow, 2);
        block(mid - 173, 44, mid + 173, 48, coal);
        block(mid - 173, 44, mid - 173 + 346 * s.num("progress") / route.length, 48, aqua);
        for (int a = 1; a < 3; a++)
            block(mid - 173 + a * 115, 41, mid - 171 + a * 115, 51, snow);
        text(mid, 61,
             s.yes("auto") ? "D E M O     /     G   TO DRIVE"
                           : "S E C T O R    0" + std::to_string(1 + s.integer("sector")),
             14, snow, 1);
        // North-up minimap, derived from the physical centreline.
        V lo = route.path.front(), hi = lo;
        for (auto v : route.path)
            for (int j : {0, 2}) {
                lo[j] = std::min(lo[j], v[j]);
                hi[j] = std::max(hi[j], v[j]);
            }
        V center = (hi + lo) * .5f;
        float zoom = 168.f / std::max(hi.x - lo.x, hi.z - lo.z);
        auto map = [&](V p) {
            return POINT{x(141 + (p.x - center.x) * zoom), x(662 + (p.z - center.z) * zoom)};
        };
        vector<POINT> xy, activePath;
        for (size_t j = 0; j < route.path.size(); j += 3) {
            auto pt = map(route.path[j]);
            xy.push_back(pt);
            if (route.arc[j] <= s.num("progress")) activePath.push_back(pt);
        }
        xy.push_back(xy.front());
        path(xy, coal, 8);
        path(xy, snow, 3);
        if (activePath.size() > 1) path(activePath, aqua, 4);
        auto a = map(w.player.feet);
        float h = s.num("heading");
        vector<POINT> arrow;
        for (float angle : {h - 2.48f, h, h + 2.48f})
            arrow.push_back({a.x + x(sinf(angle) * 10), a.y - x(cosf(angle) * 10)});
        path(arrow, coal, 11);
        path(arrow, yellow, 6);
        float sx = W - 155;
        for (int j = 0; j < 45; j++) {
            float ang = (j * 5.65f - 214) * rad;
            float r = 109;
            vector<POINT> tick;
            for (float d : {r - (j % 5 == 0 ? 19 : 11), r})
                tick.push_back({x(sx + cosf(ang) * d), x(669 + sinf(ang) * d)});
            path(tick, j * 188 < s.num("rpm") ? (j > 37 ? red : aqua) : RGB(105, 123, 127), 4);
        }
        text(mid, 682,
             s.integer("boost") > 0 ? "BOOST"
             : s.yes("drifting")    ? "DRIFT"
                                    : "N   /   NITRO    " + std::to_string(s.integer("nitro")),
             19, s.integer("boost") > 0 || s.yes("drifting") ? yellow : snow, 1, true);
        block(mid - 98, 713, mid + 98, 719, coal);
        float fill = s.integer("boost") > 0 ? s.num("boost") / 132.f : s.num("charge");
        if (fill > .005f) block(mid - 98, 713, mid - 98 + fill * 196, 719, aqua);
        for (int i = 0; i < 3; i++)
            block(mid - 97 + 66 * i, 726, mid - 39 + 66 * i, 734, i < s.integer("nitro") ? yellow : coal, 3);
        int gear = s.integer("gear");
        text(sx, 609, std::to_string(s.integer("speed")), 76, snow, 1, true);
        text(sx, 691, "K M / H", 14, snow, 1);
        block(sx - 21, 719, sx + 12, 756, yellow, 8);
        text(sx, 723, gear < 0 ? "R" : std::to_string(gear), 28, coal, 1, true);
        if (phase == "count" || w.frame - s.integer("start") < 49)
            text(mid, 185, phase == "count" ? std::to_string((s.integer("count") + 49) / 50) : "GO", 103,
                 yellow, 1, true);
        else if (s.yes("wrong"))
            text(mid, 163, "WRONG WAY    /    E", 31, yellow, 1, true);
        else if (w.frame - s.integer("lapFrame", -500) < 145)
            text(mid, 153, "LAP    " + clock(s.integer("last")), 36, aqua, 1, true);
        else if (w.frame - s.integer("splitFrame", -500) < 92)
            text(mid, 153, "SPLIT    " + clock(s.integer("split")), 29, aqua, 1, true);
        if (s.integer("speed") > s.integer("guide") + 6)
            text(mid, 231, "BRAKE     " + std::to_string(s.integer("guide")), 23, yellow, 1, true);
        if (!w.caption().empty()) text(mid, 716, w.caption(), 17, snow, 1);
    }
    if (w.paused) text(mid, 347, "P A U S E      /      P", 36, snow, 1);
    GdiFlush();
    for (int y = 0; y < height; ++y) {
        float edge = sat(1 - std::min(y, height - y) / (245.f * scale));
        for (int i = 0; i < width; ++i) {
            auto& pixel = bits[y * width + i];
            int lum = int(std::max({pixel & 255u, (pixel >> 8) & 255u, (pixel >> 16) & 255u}));
            float gradient = ready || summary ? .9f * (1 - smooth(i / (width * .61f))) : edge * edge * .51f;
            int a = std::max(lum > 8 ? std::min(255, lum * 2) : 0, int(255 * gradient));
            pixel = (pixel & 0xffffffu) | (uint32_t(a) << 24);
        }
    }
    return bits;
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
    if ((w.settings().yes("afterglow") || w.data.has("circuit")) && !w.won) id += std::to_string(w.frame);
    if (id == cache) return nullptr;
    cache = id;
    std::memset(bits, 0, size_t(width) * height * 4);
    if (!w.hud) return bits;
    if (w.settings().yes("afterglow") || w.data.has("circuit")) return race(w);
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
                float rate = 1;
                if (w.settings().yes("afterglow") && e.loop) {
                    bool driving = w.state.yes("motorOn");
                    if (e.asset == "motor") {
                        rate = std::clamp(w.state.num("rpm", 950) / 3000, .31f, 2.8f);
                        gain *= driving ? .49f + .51f * w.state.num("load") : 0;
                    }
                    if (e.asset == "air") gain *= sat(w.state.num("speed") / 140);
                    if (e.asset == "radio") gain *= driving && !w.state.yes("radioOff") ? 1 : 0;
                    if (e.asset == "skid") gain *= driving ? w.state.num("scrub") : 0;
                    if (e.asset == "siren")
                        gain *= w.state.yes("alert")
                                    ? sat(1 - (vec(w.state.at("patrol")) - w.player.feet).len() / 81)
                                    : 0;
                    if (w.paused) gain *= .2f;
                }
                if (w.data.has("circuit") && e.loop) {
                    if (e.asset == "motor") {
                        rate = std::clamp(w.state.num("rpm", 950) / 3000, .31f, 2.9f);
                        gain *= .48f + .52f * sat(w.state.num("load"));
                    } else if (e.asset == "air")
                        gain *= sat(w.state.num("speed") / 172);
                    else if (e.asset == "skid")
                        gain *= w.state.num("scrub");
                    if (w.won) gain *= .075f;
                }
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
                    it->cursor += clip.rate * rate / 44100.0;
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
    if (title.find("AFTERGLOW") != string::npos) {
        RECT desktop{};
        SystemParametersInfoW(SPI_GETWORKAREA, 0, &desktop, 0);
        SetWindowPos(handle, nullptr, (desktop.right + desktop.left - rect.right + rect.left) / 2,
                     (desktop.bottom + desktop.top - rect.bottom + rect.top) / 2, 0, 0,
                     SWP_NOSIZE | SWP_NOZORDER);
    }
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
    if (w.data.has("circuit") || (w.settings().yes("afterglow") && w.state.yes("motorOn"))) {
        keys.side = std::clamp(keys.side + float(held[VK_RIGHT] - held[VK_LEFT]), -1.f, 1.f);
        keys.forward = std::clamp(keys.forward + float(held[VK_UP] - held[VK_DOWN]), -1.f, 1.f);
        keys.jump = held[VK_SPACE];
        XINPUT_STATE pad{};
        auto now = GetTickCount64();
        if (focus && now >= pollAfter) {
            if (XInputGetState(0, &pad) == ERROR_SUCCESS) {
                auto& p = pad.Gamepad;
                float stick = p.sThumbLX / 32768.f;
                stick = std::copysign(sat((fabsf(stick) - .13f) / .87f), stick);
                if (fabsf(stick) > fabsf(keys.side)) keys.side = stick;
                float pedal = (int(p.bRightTrigger) - int(p.bLeftTrigger)) / 255.f;
                if (!keys.forward && fabsf(pedal) > .05f) keys.forward = pedal;
                WORD down = p.wButtons & ~lastPad;
                keys.jump |= bool(p.wButtons & XINPUT_GAMEPAD_A);
                keys.use |= bool(down & XINPUT_GAMEPAD_B);
                if (down & XINPUT_GAMEPAD_Y) keys.buttons.push_back("C");
                if (down & XINPUT_GAMEPAD_X) keys.buttons.push_back("G");
                if (down & XINPUT_GAMEPAD_RIGHT_SHOULDER) keys.buttons.push_back("N");
                lastPad = p.wButtons;
            } else {
                lastPad = 0;
                pollAfter = now + 1000;
            }
        }
    }
    for (auto& [letter, action] : w.data.at("bindings").fields())
        if (letter.size() == 1 && pressed((unsigned char)letter[0])) keys.buttons.push_back(letter);
    return keys;
}
} // namespace hn
