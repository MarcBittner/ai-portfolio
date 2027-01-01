// The interface between the sensors and the flight software: classic CAN frames of 8 data bytes.
// Bytes 0-1 value, 2-3 time of measurement in ms, 4 message counter, 5 flags, 6 zero, 7 checksum.
#pragma once
#include <stdint.h>

namespace can {

constexpr uint32_t kHeightId = 0x101;  // height above the pad, mm
constexpr uint32_t kAirId = 0x102;     // height from air pressure, mm
constexpr uint32_t kMotionId = 0x103;  // vertical speed from the motion sensor, mm/s, positive down
constexpr uint8_t kOnGround = 1;       // flag on the motion frame

// CRC-8 SAE J1850 over the identifier and the first seven bytes, so a frame under the wrong identifier fails too.
inline uint8_t checksum(uint32_t id, const uint8_t* data) {
    uint8_t crc = 0xFF;
    for (int i = -1; i < 7; ++i) {
        crc = static_cast<uint8_t>(crc ^ (i < 0 ? static_cast<uint8_t>(id) : data[i]));
        for (int bit = 0; bit < 8; ++bit) {
            crc = static_cast<uint8_t>((crc & 0x80) ? (crc << 1) ^ 0x1D : crc << 1);
        }
    }
    return static_cast<uint8_t>(crc ^ 0xFF);
}

}  // namespace can
