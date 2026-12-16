#include "../runtime.hpp"
#include <jni.h>
#include <stdexcept>
namespace {
std::string text(JNIEnv* e, jstring s) {
    auto chars = e->GetStringUTFChars(s, nullptr);
    std::string out(chars);
    e->ReleaseStringUTFChars(s, chars);
    return out;
}
void error(JNIEnv* e, const std::exception& x) {
    e->ThrowNew(e->FindClass("java/lang/IllegalStateException"), x.what());
}
} // namespace
extern "C" JNIEXPORT jstring JNICALL Java_dev_haeon_Player_open(JNIEnv* e, jclass, jstring root, jstring save) {
    try {
        hn::mobile::boot(text(e, root), text(e, save));
        return e->NewStringUTF(hn::mobile::bindings().c_str());
    } catch (const std::exception& x) {
        error(e, x);
        return nullptr;
    }
}
extern "C" JNIEXPORT jstring JNICALL Java_dev_haeon_Player_draw(JNIEnv* e, jclass, jint w, jint h, jdouble dt,
                                                                jfloat x, jfloat y, jfloat p, jfloat a,
                                                                jint b) {
    try {
        return e->NewStringUTF(hn::mobile::frame(w, h, dt, x, y, p, a, b).c_str());
    } catch (const std::exception& x) {
        error(e, x);
        return nullptr;
    }
}
extern "C" JNIEXPORT jstring JNICALL Java_dev_haeon_Player_audio(JNIEnv* e, jclass) {
    try {
        return e->NewStringUTF(hn::mobile::audio().c_str());
    } catch (const std::exception& x) {
        error(e, x);
        return nullptr;
    }
}
extern "C" JNIEXPORT void JNICALL Java_dev_haeon_Player_checkpoint(JNIEnv* e, jclass) {
    try {
        hn::mobile::save();
    } catch (const std::exception& x) {
        error(e, x);
    }
}

extern "C" JNIEXPORT jstring JNICALL Java_dev_haeon_Player_endpoint(JNIEnv* e, jclass) {
    try {
        return e->NewStringUTF(hn::mobile::endpoint().c_str());
    } catch (const std::exception& x) {
        error(e, x);
        return nullptr;
    }
}
extern "C" JNIEXPORT jstring JNICALL Java_dev_haeon_Player_upload(JNIEnv* e, jclass) {
    try {
        return e->NewStringUTF(hn::mobile::upload().c_str());
    } catch (const std::exception& x) {
        error(e, x);
        return nullptr;
    }
}
extern "C" JNIEXPORT void JNICALL Java_dev_haeon_Player_accept(JNIEnv* e, jclass, jbyteArray packet) {
    try {
        std::string bytes(e->GetArrayLength(packet), 0);
        e->GetByteArrayRegion(packet, 0, jsize(bytes.size()), reinterpret_cast<jbyte*>(bytes.data()));
        hn::mobile::receive(bytes);
    } catch (const std::exception& x) {
        error(e, x);
    }
}
