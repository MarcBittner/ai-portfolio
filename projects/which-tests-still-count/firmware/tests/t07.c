#include "check.h"

int main(void)
{
    warmer_t w = {0};
    sim_t s = bedside(250);

    CHECK(self_test(&w, &s) == 1);
    s.heater_ok = 0;
    CHECK(self_test(&w, &s) == 0);
    CHECK(w.alarm == ALARM_HEATER);
    return 0;
}
