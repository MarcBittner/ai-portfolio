// The bench: it holds the true height and never hands it to the flight software. It turns the aircraft's
// motion into CAN frames, and breaks the height sensor or the line in the way a landing asks for.
#include <stdint.h>
#include "can.h"

namespace {

enum Kind : int32_t { kSilent, kReturns, kFrozen, kLate, kGood };

struct Rng {
    uint32_t x;
    uint32_t next() {
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        return x;
    }
    int32_t within(int32_t low, int32_t high) { return low + static_cast<int32_t>(next() % (high - low + 1)); }
};

struct Frame {
    int32_t due_ms;
    uint32_t id;
    uint8_t data[8];
};

template <int N>
struct Queue {
    Frame items[N];
    int head, count;
    void push(const Frame& f) {
        if (count < N) {
            items[(head + count++) % N] = f;
        }
    }
    Frame pop() {
        Frame f = items[head];
        head = (head + 1) % N;
        --count;
        return f;
    }
};

constexpr int kOut = 192;

struct Bench {
    int32_t kind, fault_height, fault_ms, load;
    Rng gust_rng, noise_rng, line_rng;
    double height, speed, accel, gust;
    bool touched;
    int32_t touch_speed, touch_ms, fault_at, frozen_value, last_height_value;
    int32_t air_offset, speed_bias;
    int32_t pause_until;
    uint8_t height_counter, air_counter, motion_counter;
    Queue<128> late;  // height frames falling behind at the sensor
    Queue<256> line;  // everything waiting for the shared data line
    Frame out[kOut];
    int out_count;
};

Bench b;

double clamp(double v, double low, double high) { return v < low ? low : v > high ? high : v; }
int32_t nearest(double v) { return static_cast<int32_t>(v < 0 ? v - 0.5 : v + 0.5); }

Frame frame(uint32_t id, int32_t value, int32_t now, uint8_t counter, uint8_t flags) {
    Frame f{};
    f.id = id;
    f.data[0] = static_cast<uint8_t>(value);
    f.data[1] = static_cast<uint8_t>(value >> 8);
    f.data[2] = static_cast<uint8_t>(now);
    f.data[3] = static_cast<uint8_t>(now >> 8);
    f.data[4] = counter;
    f.data[5] = flags;
    f.data[7] = can::checksum(id, f.data);
    return f;
}

void move(double command) {
    // Drawn every cycle, so that every build meets the same gusts at the same moments.
    b.gust = clamp(0.98 * b.gust + b.gust_rng.within(-60, 60), -BENCH_GUST_MM_S2, BENCH_GUST_MM_S2);
    if (b.touched) {
        return;
    }
    const double lag = (BENCH_LAG_EMPTY_MS +
                        (BENCH_LAG_FULL_MS - BENCH_LAG_EMPTY_MS) * static_cast<double>(b.load) / BENCH_FULL_LOAD_G) /
                       1000.0;
    const double wanted = clamp((command - b.speed) / (BENCH_SPEED_RESPONSE_MS / 1000.0), -BENCH_MAX_BRAKE_MM_S2,
                                BENCH_MAX_PUSH_MM_S2);
    b.accel += (wanted - b.accel) * 0.01 / lag;
    b.speed += (b.accel + b.gust) * 0.01;
    b.height -= b.speed * 0.01;
}

void sense(int32_t now) {
    const int32_t noise_h = b.noise_rng.within(-BENCH_HEIGHT_NOISE_MM, BENCH_HEIGHT_NOISE_MM);
    const int32_t noise_a = b.noise_rng.within(-BENCH_BARO_NOISE_MM, BENCH_BARO_NOISE_MM);
    const int32_t noise_v = b.noise_rng.within(-BENCH_SPEED_NOISE_MM_S, BENCH_SPEED_NOISE_MM_S);

    int32_t measured = nearest(b.height) + noise_h;
    measured = measured < 0 ? 0 : measured;
    const bool faulty = b.fault_at >= 0;
    ++b.height_counter;
    if (!faulty) {
        b.last_height_value = measured;
    }
    const bool silent =
        faulty && (b.kind == kSilent || (b.kind == kReturns && now < b.fault_at + b.fault_ms));
    if (faulty && b.kind == kFrozen) {
        measured = b.frozen_value;
    }
    if (!silent) {
        Frame f = frame(can::kHeightId, measured, now, b.height_counter, 0);
        int32_t delay = 0;
        if (faulty && b.kind == kLate) {
            delay = (now - b.fault_at) * BENCH_LATE_GROWTH_PERCENT / (100 - BENCH_LATE_GROWTH_PERCENT);
            delay = delay > b.fault_ms ? b.fault_ms : delay;
        }
        f.due_ms = now + delay;
        b.late.push(f);
    }
    b.line.push(frame(can::kAirId, nearest(b.height) + b.air_offset + noise_a, now, ++b.air_counter, 0));
    const double reading = b.touched ? b.touch_speed : b.speed;
    b.line.push(frame(can::kMotionId, nearest(reading) + b.speed_bias + noise_v, now, ++b.motion_counter,
                      b.touched ? can::kOnGround : 0));
}

void pause_line(int32_t now) {
    const int32_t chance = b.line_rng.within(0, 99999);
    const int32_t share = b.line_rng.within(0, 99);
    const int32_t part = b.line_rng.within(0, 1000);
    if (now < b.pause_until || chance >= BENCH_PAUSE_PER_10MS) {
        return;
    }
    int32_t low = BENCH_SHORT_MIN_MS, high = BENCH_SHORT_MAX_MS;
    if (share >= BENCH_SHORT_PERCENT + BENCH_MEDIUM_PERCENT) {
        low = BENCH_LONG_MIN_MS;
        high = BENCH_LONG_MAX_MS;
    } else if (share >= BENCH_SHORT_PERCENT) {
        low = BENCH_MEDIUM_MIN_MS;
        high = BENCH_MEDIUM_MAX_MS;
    }
    b.pause_until = now + low + (high - low) * part / 1000;
}

}  // namespace

extern "C" {

void bench_init(int32_t kind, int32_t fault_height_mm, int32_t fault_ms, int32_t load_g, uint32_t gust_seed,
                uint32_t line_seed) {
    b = Bench{};
    b.kind = kind;
    b.fault_height = fault_height_mm;
    b.fault_ms = fault_ms;
    b.load = load_g;
    b.gust_rng = {gust_seed};
    b.noise_rng = {gust_seed ^ 0x9E3779B9u};
    b.line_rng = {line_seed};
    b.height = BENCH_START_HEIGHT_MM;
    b.speed = BENCH_DESCENT_MM_S;
    b.air_offset = b.noise_rng.within(-BENCH_BARO_OFFSET_MM, BENCH_BARO_OFFSET_MM);
    b.speed_bias = b.noise_rng.within(-BENCH_SPEED_BIAS_MM_S, BENCH_SPEED_BIAS_MM_S);
    b.fault_at = -1;
    b.touch_ms = -1;
    b.touch_speed = -1;
}

// One cycle of 10 ms under the given command. Returns how many frames arrive at the flight computer.
int32_t bench_step(int32_t now, int32_t command_mm_s) {
    move(command_mm_s);
    if (!b.touched && b.height <= 0) {
        b.touched = true;
        b.touch_speed = nearest(b.speed);
        b.touch_ms = now;
        b.height = 0;
        b.speed = 0;
    }
    if (b.kind != kGood && b.fault_at < 0 && !b.touched && b.height <= b.fault_height) {
        b.fault_at = now;
        b.frozen_value = b.last_height_value;
    }
    pause_line(now);
    if (now % 20 == 0) {
        sense(now);
    }
    while (b.late.count > 0 && b.late.items[b.late.head].due_ms <= now) {
        b.line.push(b.late.pop());
    }
    b.out_count = 0;
    while (now >= b.pause_until && b.line.count > 0 && b.out_count < kOut) {
        b.out[b.out_count++] = b.line.pop();
    }
    return b.out_count;
}

// A delivered frame: word 0 identifier, word 1 bytes 0-3, word 2 bytes 4-7.
uint32_t bench_frame(int32_t index, int32_t word) {
    if (index < 0 || index >= b.out_count) {
        return 0;
    }
    const Frame& f = b.out[index];
    if (word == 0) {
        return f.id;
    }
    const uint8_t* d = f.data + (word == 1 ? 0 : 4);
    return d[0] | (d[1] << 8) | (d[2] << 16) | (static_cast<uint32_t>(d[3]) << 24);
}

int32_t bench_height_mm() { return nearest(b.height); }
int32_t bench_touch_speed() { return b.touch_speed; }
int32_t bench_touch_ms() { return b.touch_ms; }
int32_t bench_fault_ms() { return b.fault_at; }

}  // extern "C"
