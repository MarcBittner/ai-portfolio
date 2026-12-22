#include <openssl/evp.h>

#include <charconv>
#include <memory>
#include <optional>
#include <string>
#include <string_view>

#include "evsdk/evsdk_trust.h"

namespace {
bool signed_by(const uint8_t *data, size_t len, const uint8_t *sig, const uint8_t *public_key) {
    std::unique_ptr<EVP_PKEY, decltype(&EVP_PKEY_free)> key(
        EVP_PKEY_new_raw_public_key(EVP_PKEY_ED25519, nullptr, public_key, 32), EVP_PKEY_free);
    std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> ctx(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    return key && ctx && EVP_DigestVerifyInit(ctx.get(), nullptr, nullptr, nullptr, key.get()) == 1 &&
           EVP_DigestVerify(ctx.get(), sig, 64, data, len) == 1;
}

std::optional<std::string_view> field(std::string_view text, std::string_view name) {
    while (!text.empty()) {
        const auto end = text.find('\n');
        const auto line = text.substr(0, end);
        if (line.size() > name.size() && line.substr(0, name.size()) == name && line[name.size()] == '=')
            return line.substr(name.size() + 1);
        if (end == std::string_view::npos) break;
        text.remove_prefix(end + 1);
    }
    return std::nullopt;
}

std::optional<uint32_t> number(std::string_view text, std::string_view name) {
    const auto value = field(text, name);
    if (!value) return std::nullopt;
    uint32_t n = 0;
    const auto r = std::from_chars(value->data(), value->data() + value->size(), n);
    if (r.ec != std::errc() || r.ptr != value->data() + value->size()) return std::nullopt;
    return n;
}

std::string sha256_hex(const uint8_t *data, size_t len) {
    unsigned char digest[EVP_MAX_MD_SIZE];
    unsigned int size = 0;
    EVP_Digest(data, len, digest, &size, EVP_sha256(), nullptr);
    std::string hex;
    for (unsigned int i = 0; i < size; ++i) {
        hex += "0123456789abcdef"[digest[i] >> 4];
        hex += "0123456789abcdef"[digest[i] & 15];
    }
    return hex;
}
}  // namespace

extern "C" {

evsdk_status evsdk_license_check(const uint8_t *text, size_t len, const uint8_t signature[64],
                                 const uint8_t public_key[32], const char *device_id, uint32_t today,
                                 uint32_t highest_day_seen) {
    if (!text || !signature || !public_key || !device_id) return EVSDK_E_INVALID_ARG;
    if (!signed_by(text, len, signature, public_key)) return EVSDK_E_SIGNATURE;
    const std::string_view body(reinterpret_cast<const char *>(text), len);
    const auto device = field(body, "device");
    const auto expires = number(body, "expires_day");
    if (!device || !expires) return EVSDK_E_INVALID_ARG;
    if (*device != device_id) return EVSDK_E_WRONG_DEVICE;
    if (today < highest_day_seen) return EVSDK_E_CLOCK_ROLLBACK;
    return today > *expires ? EVSDK_E_EXPIRED : EVSDK_OK;
}

evsdk_status evsdk_pack_check(const uint8_t *manifest, size_t len, const uint8_t signature[64],
                              const uint8_t public_key[32], const uint8_t *payload, size_t payload_len,
                              uint32_t installed_version) {
    if (!manifest || !signature || !public_key || !payload) return EVSDK_E_INVALID_ARG;
    if (!signed_by(manifest, len, signature, public_key)) return EVSDK_E_SIGNATURE;
    const std::string_view body(reinterpret_cast<const char *>(manifest), len);
    const auto version = number(body, "version");
    const auto digest = field(body, "sha256");
    if (!version || !digest) return EVSDK_E_INVALID_ARG;
    if (*version <= installed_version) return EVSDK_E_OLDER_PACK;
    return *digest == sha256_hex(payload, payload_len) ? EVSDK_OK : EVSDK_E_DIGEST;
}

}  // extern "C"
