#include "check.h"

int main(void)
{
    warmer_t w = {0};
    sim_t s = bedside(340);

    run(&w, &s, 2);
    s.air = 1;
    run(&w, &s, 5);
    CHECK(w.stopped);
    CHECK(w.heater_power == 0);
    CHECK(w.alarm == ALARM_AIR);
    return 0;
}
