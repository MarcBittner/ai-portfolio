#include "warmer.h"

/* Resting voltage of the made-up battery pack and the minutes it still gives. */
static const int LEVEL_MV[] = {11000, 11400, 11800, 12200};
static const int LEVEL_MIN[] = {5, 15, 30, 60};

int battery_minutes(int millivolts)
{
    int i = 3;

    while (i >= 0 && millivolts < LEVEL_MV[i])
        i--;
    return i < 0 ? 0 : LEVEL_MIN[i];
}

void battery_check(warmer_t *w, int millivolts)
{
    if (battery_minutes(millivolts) < LOW_BATTERY_MIN)
        alarm_raise(w, ALARM_BATTERY);
}
