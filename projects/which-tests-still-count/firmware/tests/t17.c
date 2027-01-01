#include "check.h"

int main(void)
{
    warmer_t w = {0};
    sim_t s = bedside(250);

    run(&w, &s, 2);
    CHECK(w.heater_power == 100);
    s.raw_temp = 372;
    run(&w, &s, 6);
    CHECK(w.heater_power == 0);
    CHECK(!w.stopped);
    return 0;
}
