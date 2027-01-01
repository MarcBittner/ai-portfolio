#include "warmer.h"

/* One tick of the whole device. */
void device_step(warmer_t *w, const sim_t *s)
{
    int tenths;

    if (!w->started) {
        w->started = self_test(w, s);
        return;
    }
    if (s->pause_button) {
        pause_run(w);
        pause_tick(w);
        return;
    }
    tenths = read_temperature(s->raw_temp);
    if (tenths < 0) {
        w->heater_power = 0;
        alarm_raise(w, ALARM_SENSOR);
        return;
    }
    tenths = filter_temperature(w, tenths);
    if (w->paused && !resume_run(w, tenths))
        return;
    overtemp_stop(w, tenths);
    air_check(w, s->air);
    flow_check(w, s->pulses);
    battery_check(w, s->battery_mv);
    heater_control(w, tenths);
}
