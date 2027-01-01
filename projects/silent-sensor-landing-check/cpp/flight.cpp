// Flight software for the landing. It sees raw 8-byte messages and the clock, and gives back one command:
// the vertical speed it wants. No heap, no exceptions, one fixed cycle of 10 ms.
#include <stdint.h>
#include "can.h"

namespace {

constexpr int32_t kWaitMs = FSW_WAIT_MS;  // how long without a height message before the sensor is called lost
constexpr int32_t kMaxAgeMs = FSW_MAX_AGE_MS;  // a height measured longer ago than this is not used
constexpr int32_t kOldForMs = FSW_OLD_FOR_MS;
constexpr int32_t kSlowAtMm = FSW_SLOW_AT_MM;
constexpr int32_t kDescent = FSW_DESCENT_MM_S;
constexpr int32_t kLanding = FSW_LANDING_MM_S;
constexpr int32_t kStuckCycles = FSW_STUCK_WINDOW_MS / 10;
constexpr int32_t kStuckMinMove = FSW_STUCK_MIN_MOVE_MM;
constexpr int32_t kStuckPercent = FSW_STUCK_MAX_PERCENT;
constexpr int32_t kGoodRun = FSW_GOOD_RUN;
constexpr int32_t kLastStretch = FSW_LAST_STRETCH_MM;
constexpr int32_t kHoldMs = FSW_HOLD_MS;
constexpr int32_t kSlowHigh = FSW_SLOW_HIGH_MM_S;
constexpr int32_t kSlowLow = FSW_SLOW_LOW_MM_S;
constexpr int32_t kSlowLowBelow = FSW_SLOW_LOW_BELOW_MM;

enum State : uint8_t { kComingDown, kSlowing, kHolding, kSlowLanding, kOnGround };
enum Event : uint8_t { kStart, kNearPad, kSilent, kOld, kStuck, kBack, kHoldOver, kTouched };

struct Transition {
    State from;
    Event event;
    State to;
};

// Every change of state the software can make. Nothing leaves slow landing except the ground.
constexpr Transition kTable[] = {
    {kComingDown, kNearPad, kSlowing},
    {kComingDown, kSilent, kHolding},
    {kComingDown, kOld, kHolding},
    {kComingDown, kStuck, kHolding},
    {kSlowing, kSilent, kHolding},
    {kSlowing, kOld, kHolding},
    {kSlowing, kStuck, kHolding},
    {kHolding, kBack, kComingDown},
    {kHolding, kHoldOver, kSlowLanding},
    {kComingDown, kTouched, kOnGround},
    {kSlowing, kTouched, kOnGround},
    {kHolding, kTouched, kOnGround},
    {kSlowLanding, kTouched, kOnGround},
};

struct Entry {
    int32_t time_ms;
    int32_t event;
    int32_t state;
    int32_t height_mm;
    int32_t value;
};

constexpr uint32_t kLogSize = 64;

struct Software {
    State state;
    Event lost_by;
    Entry log[kLogSize];
    uint32_t log_count;

    // Height channel.
    bool new_height;       // a usable reading arrived in this cycle
    int32_t newest_age;    // age of the newest intact message of this cycle, -1 for none
    int32_t height;
    int32_t last_rx_ms;    // last intact message, whatever its age
    int32_t last_good_ms;  // last usable reading
    int32_t old_since;
    int32_t run;
    int32_t height_counter;

    // Air pressure and motion.
    int32_t air;
    bool have_air;
    int32_t air_counter;
    int32_t speed;
    int32_t motion_counter;
    bool ground;

    // Difference between the two heights, and the copy from a second ago used once the sensor is lost.
    int32_t offset;
    int32_t trusted_offset;
    bool have_offset;

    // Movement check: readings and distance moved over the window.
    int32_t seen_height[kStuckCycles];
    int32_t seen_speed[kStuckCycles];
    int32_t filled;
    int32_t at;

    int32_t hold_since;
    int32_t now;
};

Software s;

int32_t estimate() {
    return s.have_offset && s.have_air ? s.air - s.trusted_offset : s.height;
}

void apply(Event event, int32_t value) {
    for (const Transition& t : kTable) {
        if (t.from == s.state && t.event == event) {
            const bool lost = event == kSilent || event == kOld || event == kStuck;
            const int32_t shown = (lost || s.state == kHolding || s.state == kSlowLanding) ? estimate() : s.height;
            s.state = t.to;
            if (lost) {
                s.lost_by = event;
                s.hold_since = s.now;
                s.run = 0;
            }
            if (s.log_count < kLogSize) {
                s.log[s.log_count++] = {s.now, event, t.to, shown, value};
            }
            return;
        }
    }
}

int32_t signed16(const uint8_t* data) {
    return static_cast<int16_t>(static_cast<uint16_t>(data[0] | (data[1] << 8)));
}

void receive(uint32_t id, const uint8_t* data) {
    if (data[7] != can::checksum(id, data)) {
        return;  // damaged on the way
    }
    const int32_t counter = data[4];
    if (id == can::kHeightId) {
        if (counter == s.height_counter) {
            return;  // the same message again
        }
        s.height_counter = counter;
        const uint16_t stamp = static_cast<uint16_t>(data[2] | (data[3] << 8));
        const int32_t age = static_cast<uint16_t>(static_cast<uint16_t>(s.now) - stamp);
        s.newest_age = age;
        if (age <= kMaxAgeMs) {
            s.height = data[0] | (data[1] << 8);
            s.new_height = true;
        }
    } else if (id == can::kAirId && counter != s.air_counter) {
        s.air_counter = counter;
        s.air = signed16(data);
        s.have_air = true;
    } else if (id == can::kMotionId && counter != s.motion_counter) {
        s.motion_counter = counter;
        s.speed = signed16(data);
        s.ground = s.ground || (data[5] & can::kOnGround) != 0;
    }
}

bool stuck() {
    if (s.filled < kStuckCycles) {
        return false;
    }
    int32_t moved = 0;
    for (int32_t i = 0; i < kStuckCycles; ++i) {
        moved += s.seen_speed[i] / 100;  // mm per 10 ms cycle
    }
    const int32_t change = s.seen_height[s.at] - s.height;  // the oldest reading minus the newest
    return moved >= kStuckMinMove && change * 100 < moved * kStuckPercent;
}

void forget_movement() {
    s.filled = 0;
    s.at = 0;
}

int32_t step() {
    const bool trusting = s.state == kComingDown || s.state == kSlowing;
    if (s.newest_age >= 0) {
        s.last_rx_ms = s.now;
        if (s.newest_age > kMaxAgeMs) {
            if (s.old_since < 0) {
                s.old_since = s.now;
            }
        } else {
            s.old_since = -1;
        }
    }
    if (s.new_height) {
        s.run = (s.now - s.last_good_ms <= 50) ? s.run + 1 : 1;
        s.last_good_ms = s.now;
    }
    if (s.ground) {
        apply(kTouched, s.speed);
    }
    if (trusting && s.state != kOnGround) {
        if (s.new_height && s.have_air) {
            const int32_t difference = s.air - s.height;
            s.offset = s.have_offset ? s.offset + (difference - s.offset) / 16 : difference;
            if (!s.have_offset) {
                s.trusted_offset = s.offset;
                s.have_offset = true;
            } else if (s.now % 1000 == 0) {
                s.trusted_offset = s.offset;
            }
        }
        bool standing_still = false;
        if (s.new_height) {
            standing_still = stuck();
        }
        if (s.height_counter >= 0) {  // nothing to compare before the first reading
            s.seen_height[s.at] = s.height;
            s.seen_speed[s.at] = s.speed;
            s.at = (s.at + 1) % kStuckCycles;
            s.filled = s.filled < kStuckCycles ? s.filled + 1 : s.filled;
        }

        if (s.now - s.last_rx_ms >= kWaitMs) {
            apply(kSilent, s.now - s.last_rx_ms);
        } else if (s.old_since >= 0 && s.now - s.old_since >= kOldForMs) {
            apply(kOld, s.newest_age >= 0 ? s.newest_age : kMaxAgeMs);
        } else if (standing_still) {
            apply(kStuck, kStuckCycles * 10);
        } else if (s.new_height && s.height < kSlowAtMm) {
            apply(kNearPad, s.height);
        }
    } else if (s.state == kHolding) {
        // A number that stood still cannot be told from a good one while the aircraft hovers, so it stays lost.
        if (s.lost_by != kStuck && s.run >= kGoodRun && s.new_height && s.height > kLastStretch &&
            estimate() > kLastStretch) {
            apply(kBack, s.run);
            forget_movement();
            s.old_since = -1;
        } else if (s.now - s.hold_since >= kHoldMs) {
            apply(kHoldOver, s.now - s.hold_since);
        }
    }
    s.new_height = false;
    s.newest_age = -1;

    switch (s.state) {
        case kComingDown:
            return kDescent;
        case kSlowing:
            return kLanding;
        case kSlowLanding:
            return estimate() > kSlowLowBelow ? kSlowHigh : kSlowLow;
        case kHolding:
        case kOnGround:
            break;
    }
    return 0;
}

}  // namespace

extern "C" {

void fsw_reset() {
    s = Software{};
    s.state = kComingDown;
    s.newest_age = -1;
    s.old_since = -1;
    s.height_counter = -1;
    s.air_counter = -1;
    s.motion_counter = -1;
    s.speed = kDescent;
    s.log[0] = {0, kStart, kComingDown, 0, kDescent};
    s.log_count = 1;
}

// One received frame: identifier and its 8 bytes, low half first. Call before the step of the same cycle.
void fsw_rx(uint32_t now_ms, uint32_t id, uint32_t low, uint32_t high) {
    s.now = static_cast<int32_t>(now_ms);
    uint8_t data[8];
    for (int i = 0; i < 4; ++i) {
        data[i] = static_cast<uint8_t>(low >> (8 * i));
        data[i + 4] = static_cast<uint8_t>(high >> (8 * i));
    }
    receive(id, data);
}

// One cycle. Returns the wanted vertical speed in mm/s, positive down.
int32_t fsw_step(uint32_t now_ms) {
    s.now = static_cast<int32_t>(now_ms);
    return step();
}

int32_t fsw_state() { return s.state; }
uint32_t fsw_log_count() { return s.log_count; }

int32_t fsw_log(uint32_t index, uint32_t field) {
    if (index >= s.log_count) {
        return 0;
    }
    const Entry& e = s.log[index];
    const int32_t fields[] = {e.time_ms, e.event, e.state, e.height_mm, e.value};
    return field < 5 ? fields[field] : 0;
}

}  // extern "C"
