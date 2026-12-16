// Offscreen integration check for the native mobile code, independent of the UI toolkit.
#include "runtime.hpp"
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <array>
#include <cmath>
#include <iostream>
#include <set>
#include <stdexcept>

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    try {
        auto check = [](bool ok) {
            if (!ok) throw std::runtime_error("EGL setup or pixel test failed");
        };
        EGLDisplay d = eglGetDisplay(EGL_DEFAULT_DISPLAY);
        check(d != EGL_NO_DISPLAY && eglInitialize(d, nullptr, nullptr));
        check(eglBindAPI(EGL_OPENGL_ES_API));
        EGLint cfg[] = {EGL_SURFACE_TYPE,
                        EGL_PBUFFER_BIT,
                        EGL_RENDERABLE_TYPE,
                        EGL_OPENGL_ES3_BIT,
                        EGL_RED_SIZE,
                        8,
                        EGL_GREEN_SIZE,
                        8,
                        EGL_BLUE_SIZE,
                        8,
                        EGL_DEPTH_SIZE,
                        24,
                        EGL_NONE};
        EGLConfig config{};
        EGLint count = 0;
        check(eglChooseConfig(d, cfg, &config, 1, &count) && count == 1);
        EGLint surfaceInfo[] = {EGL_WIDTH, 480, EGL_HEIGHT, 270, EGL_NONE};
        EGLSurface s = eglCreatePbufferSurface(d, config, surfaceInfo);
        EGLint info[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
        EGLContext c = eglCreateContext(d, config, EGL_NO_CONTEXT, info);
        check(c != EGL_NO_CONTEXT && s != EGL_NO_SURFACE && eglMakeCurrent(d, s, s, c));
        std::cout << glGetString(GL_RENDERER) << " | " << glGetString(GL_VERSION) << std::endl;
        hn::mobile::boot(argv[1], argv[2]);
        for (int pass = 0; pass < 2; pass++) {
            for (int i = 0; i < 12; i++)
                hn::mobile::frame(480, 270, 1. / 30., 0, .2f, 0, .4f, i == 1 ? 8 : 0);
            std::array<unsigned, 480 * 270> pixels;
            glReadPixels(0, 0, 480, 270, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());
            std::set<unsigned> colors(pixels.begin(), pixels.end());
            std::cout << colors.size() << " distinct colors" << std::endl;
            check(glGetError() == GL_NO_ERROR && colors.size() > 128);
            hn::mobile::save();
            if (!pass) hn::mobile::frame(480, 270, 1. / 60., 0, 0, 0, 0, 4);
        }
        eglMakeCurrent(d, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        eglDestroyContext(d, c);
        eglDestroySurface(d, s);
        eglTerminate(d);
        return 0;
    } catch (std::exception& err) {
        std::cerr << err.what() << std::endl;
        return 1;
    }
}
