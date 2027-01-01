// The same two parts built natively, so the compiler's address and undefined-behavior checks can watch them.
// Reads one landing per line on standard input, prints one JSON line per landing.
#include <stdint.h>
#include <stdio.h>

extern "C" {
void bench_init(int32_t, int32_t, int32_t, int32_t, uint32_t, uint32_t);
int32_t bench_step(int32_t, int32_t);
uint32_t bench_frame(int32_t, int32_t);
int32_t bench_touch_speed();
int32_t bench_touch_ms();
int32_t bench_fault_ms();
void fsw_reset();
void fsw_rx(uint32_t, uint32_t, uint32_t, uint32_t);
int32_t fsw_step(uint32_t);
int32_t fsw_state();
uint32_t fsw_log_count();
int32_t fsw_log(uint32_t, uint32_t);
}

int main() {
    int kind, fault_height, fault_ms, load;
    unsigned gust, line;
    while (scanf("%d %d %d %d %u %u", &kind, &fault_height, &fault_ms, &load, &gust, &line) == 6) {
        bench_init(kind, fault_height, fault_ms, load, gust, line);
        fsw_reset();
        int32_t command = fsw_step(0);
        for (int32_t now = 10; now <= 120000 && fsw_state() != 4; now += 10) {
            const int32_t frames = bench_step(now, command);
            for (int32_t i = 0; i < frames; ++i) {
                fsw_rx(now, bench_frame(i, 0), bench_frame(i, 1), bench_frame(i, 2));
            }
            command = fsw_step(now);
        }
        bool broke_off = false, noticed = false;
        const int32_t fault = bench_fault_ms();
        int32_t state_at_fault = 0;
        for (uint32_t i = 0; i < fsw_log_count(); ++i) {
            const int32_t time = fsw_log(i, 0), state = fsw_log(i, 2);
            broke_off = broke_off || state == 2;
            noticed = noticed || (fault >= 0 && time >= fault && state == 2);
            if (fault >= 0 && time < fault) {
                state_at_fault = state;
            }
        }
        noticed = noticed || state_at_fault == 2 || state_at_fault == 3;
        printf("{\"touchdown_mm_s\":%d,\"touchdown_ms\":%d,\"fault_ms\":%d,\"broke_off\":%s,\"noticed\":%s,\"log\":[",
               bench_touch_speed(), bench_touch_ms(), fault, broke_off ? "true" : "false", noticed ? "true" : "false");
        for (uint32_t i = 0; i < fsw_log_count(); ++i) {
            printf("%s[%d,%d,%d,%d]", i ? "," : "", fsw_log(i, 0), fsw_log(i, 1), fsw_log(i, 2), fsw_log(i, 3));
        }
        printf("]}\n");
    }
    return 0;
}
