/* Frozen copy of the 1.0 header. Never edit: it stands for clients already in the field. */
#ifndef EVSDK_1_0_H
#define EVSDK_1_0_H
#include <stddef.h>
#include <stdint.h>

typedef struct { uint32_t struct_size; uint32_t sample_rate_hz; uint32_t hangover_ms; } evsdk_config;
typedef struct { uint32_t type; uint32_t time_ms; float level_db; } evsdk_event;
typedef struct evsdk_session evsdk_session;
typedef void (*evsdk_event_cb)(const evsdk_event *event, void *user);

uint32_t evsdk_version(void);
const char *evsdk_status_name(int status);
int evsdk_create(const evsdk_config *config, evsdk_session **out);
int evsdk_start(evsdk_session *session, evsdk_event_cb callback, void *user);
int evsdk_feed(evsdk_session *session, const int16_t *pcm, size_t samples);
int evsdk_stop(evsdk_session *session);
void evsdk_destroy(evsdk_session *session);
#endif
