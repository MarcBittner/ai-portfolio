#include <stdio.h>

#include "warmer.h"

#define CHECK(c) do { if (!(c)) { puts("not true: " #c); return 1; } } while (0)

static inline sim_t bedside(int tenths)
{
    sim_t s = {0};

    s.raw_temp = tenths;
    s.heater_ok = 1;
    s.pulses = 5;
    s.battery_mv = 12300;
    return s;
}

static inline void run(warmer_t *w, const sim_t *s, int ticks)
{
    while (ticks-- > 0)
        device_step(w, s);
}
