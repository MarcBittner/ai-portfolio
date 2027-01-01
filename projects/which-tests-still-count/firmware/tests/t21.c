#include "check.h"

int main(void)
{
    warmer_t w = {0};
    int i;

    pause_run(&w);
    for (i = 0; i < 3000; i++)
        pause_tick(&w);
    CHECK(resume_run(&w, 360) == 0);
    CHECK(!w.started);
    CHECK(w.heater_power == 0);
    CHECK(w.restarts == 1);
    CHECK(w.alarm == ALARM_CHECK);
    return 0;
}
