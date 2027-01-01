#include "check.h"

int main(void)
{
    warmer_t w = {0};

    w.heater_power = 80;
    pause_run(&w);
    CHECK(w.paused);
    CHECK(w.heater_power == 0);
    return 0;
}
