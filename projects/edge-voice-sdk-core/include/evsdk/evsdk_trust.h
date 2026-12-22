/* Offline checks: everything needed is on the device; nothing calls home. */
#ifndef EVSDK_TRUST_H
#define EVSDK_TRUST_H
#include "evsdk.h"

#ifdef __cplusplus
extern "C" {
#endif

/* license text: "device=<id>\nexpires_day=<n>\n", signed with Ed25519 */
evsdk_status evsdk_license_check(const uint8_t *text, size_t text_len, const uint8_t signature[64],
                                 const uint8_t public_key[32], const char *device_id,
                                 uint32_t today, uint32_t highest_day_seen);

/* manifest text: "version=<n>\nsha256=<hex of payload>\n", signed with Ed25519 */
evsdk_status evsdk_pack_check(const uint8_t *manifest, size_t manifest_len, const uint8_t signature[64],
                              const uint8_t public_key[32], const uint8_t *payload, size_t payload_len,
                              uint32_t installed_version);

#ifdef __cplusplus
}
#endif
#endif
