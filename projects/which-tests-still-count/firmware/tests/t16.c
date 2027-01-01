#include "check.h"

int main(void)
{
    warmer_t w = {0};
    int i;

    pause_run(&w);
    for (i = 0; i < 10; i++)
        pause_tick(&w);
    CHECK(w.pause_ms == 1000);
    CHECK(w.heater_power == 0);
    return 0;
}
