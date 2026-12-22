#include <cstdio>
#include <cstdlib>
#include <vector>

#include "evsdk/evsdk.h"

#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "failed line %d: %s\n", __LINE__, #x); std::exit(1); } } while (0)

static void collect(const evsdk_event *e, void *user) { static_cast<std::vector<evsdk_event> *>(user)->push_back(*e); }

static std::vector<int16_t> burst() {
    std::vector<int16_t> pcm(16000 * 2, 0);
    for (int i = 4800; i < 16000; ++i) pcm[i] = (i / 40) % 2 ? 6000 : -6000;
    return pcm;
}

static std::vector<evsdk_event> run(size_t chunk) {
    const evsdk_config config{sizeof(evsdk_config), 16000, 300, -35.0f};
    evsdk_session *s = nullptr;
    std::vector<evsdk_event> events;
    const auto pcm = burst();
    CHECK(evsdk_create(&config, &s) == EVSDK_OK);
    CHECK(evsdk_feed(s, pcm.data(), 1) == EVSDK_E_BAD_STATE);
    CHECK(evsdk_start(s, collect, &events) == EVSDK_OK);
    CHECK(evsdk_start(s, collect, &events) == EVSDK_E_BAD_STATE);
    for (size_t at = 0; at < pcm.size(); at += chunk)
        CHECK(evsdk_feed(s, pcm.data() + at, at + chunk > pcm.size() ? pcm.size() - at : chunk) == EVSDK_OK);
    CHECK(evsdk_stop(s) == EVSDK_OK);
    CHECK(evsdk_stop(s) == EVSDK_E_BAD_STATE);
    evsdk_health health{};
    health.struct_size = sizeof health;
    CHECK(evsdk_get_health(s, &health) == EVSDK_OK);
    CHECK(health.utterances == 1 && health.samples_in == pcm.size() && health.rejected_calls == 3);
    evsdk_destroy(s);
    return events;
}

int main() {
    const auto whole = run(32000), tiny = run(7);
    CHECK(whole.size() == 3 && tiny.size() == 3);
    for (size_t i = 0; i < whole.size(); ++i) CHECK(whole[i].type == tiny[i].type && whole[i].time_ms == tiny[i].time_ms);
    CHECK(whole[0].type == EVSDK_EVENT_SPEECH_START && whole[0].time_ms == 320);
    CHECK(whole[2].type == EVSDK_EVENT_SPEECH_END && whole[2].time_ms == 1300);

    evsdk_session *s = nullptr;
    const evsdk_config bad_rate{sizeof(evsdk_config), 11025, 300, -35.0f};
    const evsdk_config too_small{4, 16000, 300, -35.0f};
    CHECK(evsdk_create(&bad_rate, &s) == EVSDK_E_INVALID_ARG);
    CHECK(evsdk_create(&too_small, &s) == EVSDK_E_INVALID_ARG);
    CHECK(evsdk_select_backend(EVSDK_BACKEND_NPU | EVSDK_BACKEND_CPU, EVSDK_BACKEND_GPU | EVSDK_BACKEND_CPU) == EVSDK_BACKEND_CPU);
    CHECK(evsdk_select_backend(7, 7) == EVSDK_BACKEND_NPU);
    std::puts("core tests passed");
}
