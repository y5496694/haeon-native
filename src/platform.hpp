#pragma once
#include "world.hpp"
#include <windows.h>
namespace hn {
void checkHr(HRESULT hr, const char* purpose);
std::wstring wide(const string& text);
string narrow(const std::wstring& text);
fs::path executableFolder();
struct Pixels {
    int w, h;
    vector<unsigned char> data;
};
Pixels decodeImage(const string& bytes);
void savePng(const fs::path& path, int w, int h, const void* pixels, unsigned stride);
class Hud {
    HDC dc = nullptr;
    HBITMAP bitmap = nullptr;
    HGDIOBJ original = nullptr;
    uint32_t* bits = nullptr;
    int width, height;
    float scale;
    string cache;
    std::map<int, HFONT> fonts;
    void print(int x, int y, string text, int size, bool center = false, bool gold = false);
    const void* race(const World&);
    void diamond(int x, int y, int r, bool full);

  public:
    Hud(int w, int h);
    ~Hud();
    const void* draw(const World& world);
};
class Sound {
    struct Mixer;
    std::unique_ptr<Mixer> mixer;

  public:
    explicit Sound(bool enable);
    ~Sound();
    void update(World& w);
    void clear();
};
class Window {
    static LRESULT CALLBACK procedure(HWND, UINT, WPARAM, LPARAM);
    WORD lastPad = 0;
    ULONGLONG pollAfter = 0;
    bool held[256]{}, edge[256]{};
    int dx = 0, dy = 0;
    bool focus = false, locked = false;
    void lock(bool enabled);

  public:
    HWND handle = nullptr;
    bool open = true;
    Window(int width, int height, const string& title, bool captureMouse);
    ~Window();
    void pump();
    bool pressed(int key);
    Input readInput(World& w);
};
} // namespace hn
