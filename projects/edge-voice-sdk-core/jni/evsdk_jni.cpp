#include <jni.h>

#include <memory>
#include <vector>

#include "evsdk/evsdk.h"

namespace {
struct Handle {
    evsdk_session *session = nullptr;
    jobject listener = nullptr;
    JNIEnv *env = nullptr;  // valid only inside the current native call
    jmethodID on_event = nullptr;
};

Handle *from(jlong h) { return reinterpret_cast<Handle *>(h); }

void raise(JNIEnv *env, evsdk_status status) {
    if (status == EVSDK_OK || env->ExceptionCheck()) return;
    jclass cls = env->FindClass("dev/evsdk/Session$EvsdkException");
    jmethodID ctor = env->GetMethodID(cls, "<init>", "(ILjava/lang/String;)V");
    jstring name = env->NewStringUTF(evsdk_status_name(status));
    env->Throw(static_cast<jthrowable>(env->NewObject(cls, ctor, static_cast<jint>(status), name)));
}

void forward(const evsdk_event *event, void *user) {
    auto *h = static_cast<Handle *>(user);
    // A listener that threw must not be called again before Java sees the exception.
    if (h->env->ExceptionCheck()) return;
    h->env->CallVoidMethod(h->listener, h->on_event, static_cast<jint>(event->type),
                           static_cast<jlong>(event->time_ms), static_cast<jfloat>(event->level_db));
}
}  // namespace

extern "C" {

JNIEXPORT jlong JNICALL Java_dev_evsdk_Session_nativeCreate(JNIEnv *env, jclass, jint rate, jint hangover, jfloat db) {
    auto handle = std::make_unique<Handle>();
    const evsdk_config config{sizeof(evsdk_config), static_cast<uint32_t>(rate), static_cast<uint32_t>(hangover), db};
    const evsdk_status status = evsdk_create(&config, &handle->session);
    if (status != EVSDK_OK) {
        raise(env, status);
        return 0;
    }
    return reinterpret_cast<jlong>(handle.release());
}

JNIEXPORT void JNICALL Java_dev_evsdk_Session_nativeStart(JNIEnv *env, jclass, jlong h, jobject listener) {
    Handle *handle = from(h);
    jmethodID method = env->GetMethodID(env->GetObjectClass(listener), "onEvent", "(IJF)V");
    if (!method) return;
    const evsdk_status status = evsdk_start(handle->session, forward, handle);
    if (status != EVSDK_OK) return raise(env, status);
    if (handle->listener) env->DeleteGlobalRef(handle->listener);
    handle->listener = env->NewGlobalRef(listener);
    handle->on_event = method;
}

JNIEXPORT void JNICALL Java_dev_evsdk_Session_nativeFeed(JNIEnv *env, jclass, jlong h, jshortArray pcm) {
    Handle *handle = from(h);
    std::vector<int16_t> copy(static_cast<size_t>(env->GetArrayLength(pcm)));
    env->GetShortArrayRegion(pcm, 0, static_cast<jsize>(copy.size()), reinterpret_cast<jshort *>(copy.data()));
    handle->env = env;
    raise(env, evsdk_feed(handle->session, copy.data(), copy.size()));
}

JNIEXPORT void JNICALL Java_dev_evsdk_Session_nativeStop(JNIEnv *env, jclass, jlong h) {
    Handle *handle = from(h);
    handle->env = env;
    raise(env, evsdk_stop(handle->session));
}

JNIEXPORT void JNICALL Java_dev_evsdk_Session_nativeDestroy(JNIEnv *env, jclass, jlong h) {
    Handle *handle = from(h);
    evsdk_destroy(handle->session);
    if (handle->listener) env->DeleteGlobalRef(handle->listener);
    delete handle;
}

}  // extern "C"
