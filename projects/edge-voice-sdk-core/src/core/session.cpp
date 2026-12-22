#include <cmath>
#include <cstddef>
#include <cstring>
#include <memory>
#include <new>
#include <vector>

#include "evsdk/evsdk.h"

#ifdef EVSDK_BREAK_ABI
// The release checks build this on purpose: a field moved, which an already compiled client cannot know.
struct wire_config { uint32_t struct_size, sample_rate_hz; float threshold_db; uint32_t hangover_ms; };
#else
using wire_config = evsdk_config;
#endif

namespace {
constexpr uint32_t kFrameMs = 20;
constexpr uint32_t kPartialMs = 500;
constexpr float kDefaultThresholdDb = -35.0f;
constexpr size_t kConfig10Size = offsetof(evsdk_config, threshold_db);

enum class State { Ready, Running };
}  // namespace

struct evsdk_session {
    evsdk_config config{};
    State state = State::Ready;
    evsdk_event_cb callback = nullptr;
    void *user = nullptr;
    std::vector<int16_t> frame;
    size_t filled = 0;
    uint32_t clock_ms = 0, silent_ms = 0, voiced_ms = 0;
    bool in_speech = false;
    uint64_t samples_in = 0, utterances = 0, rejected = 0;

    void emit(evsdk_event_type type, float level_db) {
        const evsdk_event event{static_cast<uint32_t>(type), clock_ms, level_db};
        callback(&event, user);
    }

    void end_utterance(float level_db) {
        in_speech = false;
        emit(EVSDK_EVENT_SPEECH_END, level_db);
    }

    void process_frame() {
        double sum = 0;
        for (int16_t s : frame) sum += static_cast<double>(s) * s;
        const double rms = std::sqrt(sum / frame.size()) / 32768.0;
        const float level = rms > 0 ? static_cast<float>(20 * std::log10(rms)) : -96.0f;
        clock_ms += kFrameMs;
        if (level > config.threshold_db) {
            silent_ms = 0;
            if (!in_speech) {
                in_speech = true;
                voiced_ms = 0;
                ++utterances;
                emit(EVSDK_EVENT_SPEECH_START, level);
            }
            voiced_ms += kFrameMs;
            if (voiced_ms % kPartialMs == 0) emit(EVSDK_EVENT_PARTIAL, level);
        } else if (in_speech) {
            silent_ms += kFrameMs;
            if (silent_ms >= config.hangover_ms) end_utterance(level);
        }
    }

    evsdk_status reject() {
        ++rejected;
        return EVSDK_E_BAD_STATE;
    }
};

extern "C" {

uint32_t evsdk_version(void) { return (EVSDK_VERSION_MAJOR << 16) | EVSDK_VERSION_MINOR; }

const char *evsdk_status_name(evsdk_status status) {
    static const char *names[] = {"OK", "E_INVALID_ARG", "E_BAD_STATE", "E_SIGNATURE", "E_WRONG_DEVICE",
                                  "E_EXPIRED", "E_CLOCK_ROLLBACK", "E_DIGEST", "E_OLDER_PACK"};
    const auto i = static_cast<unsigned>(status);
    return i < sizeof names / sizeof *names ? names[i] : "E_UNKNOWN";
}

evsdk_status evsdk_create(const evsdk_config *config, evsdk_session **out) {
    if (!config || !out || config->struct_size < kConfig10Size) return EVSDK_E_INVALID_ARG;
    wire_config wire{};
    wire.threshold_db = kDefaultThresholdDb;
    // Copy only what the caller's header knew about; newer fields keep their defaults.
    std::memcpy(&wire, config, config->struct_size < sizeof wire ? config->struct_size : sizeof wire);
    if (wire.sample_rate_hz != 8000 && wire.sample_rate_hz != 16000 && wire.sample_rate_hz != 48000)
        return EVSDK_E_INVALID_ARG;
    try {
        auto session = std::make_unique<evsdk_session>();
        session->config = {sizeof(evsdk_config), wire.sample_rate_hz, wire.hangover_ms, wire.threshold_db};
        session->frame.resize(wire.sample_rate_hz / 1000 * kFrameMs);
        *out = session.release();
    } catch (const std::bad_alloc &) {
        return EVSDK_E_INVALID_ARG;
    }
    return EVSDK_OK;
}

evsdk_status evsdk_start(evsdk_session *s, evsdk_event_cb callback, void *user) {
    if (!s || !callback) return EVSDK_E_INVALID_ARG;
    if (s->state != State::Ready) return s->reject();
    s->callback = callback;
    s->user = user;
    s->filled = 0;
    s->clock_ms = s->silent_ms = s->voiced_ms = 0;
    s->in_speech = false;
    s->state = State::Running;
    return EVSDK_OK;
}

evsdk_status evsdk_feed(evsdk_session *s, const int16_t *pcm, size_t samples) {
    if (!s || (!pcm && samples)) return EVSDK_E_INVALID_ARG;
    if (s->state != State::Running) return s->reject();
    s->samples_in += samples;
    for (size_t i = 0; i < samples; ++i) {
        s->frame[s->filled++] = pcm[i];
        if (s->filled == s->frame.size()) {
            s->filled = 0;
            s->process_frame();
        }
    }
    return EVSDK_OK;
}

evsdk_status evsdk_stop(evsdk_session *s) {
    if (!s) return EVSDK_E_INVALID_ARG;
    if (s->state != State::Running) return s->reject();
    if (s->in_speech) s->end_utterance(-96.0f);
    s->state = State::Ready;
    return EVSDK_OK;
}

void evsdk_destroy(evsdk_session *s) { delete s; }

evsdk_status evsdk_get_health(const evsdk_session *s, evsdk_health *out) {
    if (!s || !out || out->struct_size < sizeof(evsdk_health)) return EVSDK_E_INVALID_ARG;
    out->samples_in = s->samples_in;
    out->utterances = s->utterances;
    out->rejected_calls = s->rejected;
    return EVSDK_OK;
}

evsdk_backend evsdk_select_backend(uint32_t device, uint32_t model) {
    const uint32_t usable = device & model;
    if (usable & EVSDK_BACKEND_NPU) return EVSDK_BACKEND_NPU;
    if (usable & EVSDK_BACKEND_GPU) return EVSDK_BACKEND_GPU;
    return EVSDK_BACKEND_CPU;
}

}  // extern "C"
