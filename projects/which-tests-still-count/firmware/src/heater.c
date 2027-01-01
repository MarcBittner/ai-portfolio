#include "warmer.h"

/* Heater power in percent, by whole degrees still missing. */
static const int POWER_TABLE[] = {20, 35, 55, 80, 100};

void heater_control(warmer_t *w, int tenths)
{
    int below;

    if (w->stopped || tenths >= TARGET_TENTHS) {
        w->heater_power = 0;
        return;
    }
    below = (TARGET_TENTHS - tenths) / 10;
    if (below > 4)
        below = 4;
    w->heater_power = POWER_TABLE[below];
}

void overtemp_stop(warmer_t *w, int tenths)
{
    if (tenths >= OVERTEMP_TENTHS) {
        w->stopped = 1;
        w->heater_power = 0;
        alarm_raise(w, ALARM_HOT);
    }
}
