#include "check.h"

int main(void)
{
    warmer_t w = {0};

    heater_control(&w, 362);
    CHECK(w.heater_power > 0);
    heater_control(&w, 370);
    CHECK(w.heater_power == 0);
    return 0;
}
