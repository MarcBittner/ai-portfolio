/* Public C API, version 1.2. ABI rules: structs start with struct_size and grow only at the end;
 * exported functions are never removed or changed within major version 1. */
#ifndef EVSDK_H
#define EVSDK_H
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define EVSDK_VERSION_MAJOR 1
#define EVSDK_VERSION_MINOR 2

typedef enum {
    EVSDK_OK = 0,
    EVSDK_E_INVALID_ARG = 1,
    EVSDK_E_BAD_STATE = 2,
    EVSDK_E_SIGNATURE = 3,
    EVSDK_E_WRONG_DEVICE = 4,
    EVSDK_E_EXPIRED = 5,
    EVSDK_E_CLOCK_ROLLBACK = 6,
    EVSDK_E_DIGEST = 7,
    EVSDK_E_OLDER_PACK = 8
} evsdk_status;

typedef enum { EVSDK_EVENT_SPEECH_START = 1, EVSDK_EVENT_PARTIAL = 2, EVSDK_EVENT_SPEECH_END = 3 } evsdk_event_type;

typedef struct {
    uint32_t struct_size;
    uint32_t sample_rate_hz;
    uint32_t hangover_ms; /* silence that ends an utterance */
    float threshold_db;   /* since 1.1; dBFS, default -35 */
} evsdk_config;

typedef struct {
    uint32_t type;
    uint32_t time_ms;
    float level_db;
} evsdk_event;

typedef struct {
    uint32_t struct_size;
    uint64_t samples_in;
    uint64_t utterances;
    uint64_t rejected_calls;
} evsdk_health; /* since 1.2 */

typedef enum { EVSDK_BACKEND_CPU = 1, EVSDK_BACKEND_GPU = 2, EVSDK_BACKEND_NPU = 4 } evsdk_backend;

typedef struct evsdk_session evsdk_session;
typedef void (*evsdk_event_cb)(const evsdk_event *event, void *user);

uint32_t evsdk_version(void); /* (major << 16) | minor */
const char *evsdk_status_name(evsdk_status status);

/* Lifecycle: create -> start -> feed* -> stop -> (start again | destroy). Callbacks run on the feeding thread. */
evsdk_status evsdk_create(const evsdk_config *config, evsdk_session **out);
evsdk_status evsdk_start(evsdk_session *session, evsdk_event_cb callback, void *user);
evsdk_status evsdk_feed(evsdk_session *session, const int16_t *pcm, size_t samples);
evsdk_status evsdk_stop(evsdk_session *session);
void evsdk_destroy(evsdk_session *session);

evsdk_status evsdk_get_health(const evsdk_session *session, evsdk_health *out);                 /* since 1.2 */
evsdk_backend evsdk_select_backend(uint32_t device_backends, uint32_t model_backends);          /* since 1.2 */

#ifdef __cplusplus
}
#endif
#endif
