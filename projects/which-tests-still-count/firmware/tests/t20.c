#include "check.h"

int main(void)
{
    warmer_t w = {0};
    sim_t s = bedside(340);

    run(&w, &s, 3);
    s.pause_button = 1;
    run(&w, &s, 20);
    CHECK(w.heater_power == 0);
    s.pause_button = 0;
    run(&w, &s, 2);
    CHECK(w.heater_power > 0);
    s.raw_temp = 2000;
    run(&w, &s, 1);
    CHECK(w.heater_power == 0);
    CHECK(w.alarm == ALARM_SENSOR);
    return 0;
}
