#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

// Wire format: [u8 length][length bytes of payload], repeated.
inline std::vector<std::string> decode(const uint8_t* buf, size_t size) {
    std::vector<std::string> frames;
    size_t pos = 0;
    while (pos < size) {
        uint8_t len = buf[pos++];
        if (len > size - pos) break;  // truncated frame: stop, do not read past the end
        frames.emplace_back(reinterpret_cast<const char*>(buf + pos), len);
        pos += len;
    }
    return frames;
}
