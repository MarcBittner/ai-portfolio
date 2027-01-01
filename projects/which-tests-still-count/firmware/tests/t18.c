#include "check.h"

int main(void)
{
    warmer_t w = {0};
    sim_t s = bedside(360);

    run(&w, &s, 2);
    s.raw_temp = 430;
    run(&w, &s, 8);
    CHECK(w.stopped);
    s.raw_temp = 300;
    run(&w, &s, 8);
    CHECK(w.heater_power == 0);
    return 0;
}
