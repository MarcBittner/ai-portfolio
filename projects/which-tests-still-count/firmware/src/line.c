#include "warmer.h"

/* Small bubbles close together add up: clear fluid lowers the count slowly. */
void air_check(warmer_t *w, int air)
{
    if (!air) {
        if (w->air_ms > 0)
            w->air_ms -= TICK_MS;
        return;
    }
    w->air_ms += TICK_MS;
    if (w->air_ms >= AIR_STOP_MS) {
        w->stopped = 1;
        w->heater_power = 0;
        alarm_raise(w, ALARM_AIR);
    }
}

void flow_check(warmer_t *w, int pulses)
{
    if (pulses > 0) {
        w->quiet_ms = 0;
        return;
    }
    w->quiet_ms += TICK_MS;
    if (w->quiet_ms >= NO_FLOW_MS)
        alarm_raise(w, ALARM_FLOW);
}
