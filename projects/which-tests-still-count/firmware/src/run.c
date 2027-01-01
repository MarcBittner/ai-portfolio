#include "warmer.h"

void pause_run(warmer_t *w)
{
    w->paused = 1;
    w->heater_power = 0;
}

void pause_tick(warmer_t *w)
{
    w->pause_ms += TICK_MS;
}

/* Returns 1 when heating may go on. */
int resume_run(warmer_t *w, int tenths)
{
    if (tenths >= OVERTEMP_TENTHS)
        return 0;
    if (w->pause_ms >= LONG_PAUSE_MS) {
        w->started = 0;
        w->heater_power = 0;
        w->restarts += 1;
        w->pause_ms = 0;
        alarm_raise(w, ALARM_CHECK);
        return 0;
    }
    w->paused = 0;
    w->pause_ms = 0;
    return 1;
}

int self_test(warmer_t *w, const sim_t *s)
{
    w->paused = 0;
    w->heater_power = 0;
    w->next = 0;
    w->filled = 0;
    w->air_ms = 0;
    w->quiet_ms = 0;
    w->pause_ms = 0;
    if (read_temperature(s->raw_temp) < 0) {
        alarm_raise(w, ALARM_SENSOR);
        return 0;
    }
    if (!s->heater_ok) {
        alarm_raise(w, ALARM_HEATER);
        return 0;
    }
    return 1;
}
