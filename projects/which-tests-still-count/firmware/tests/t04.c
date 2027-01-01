#include "check.h"

int main(void)
{
    warmer_t w = {0};

    heater_control(&w, 320);
    CHECK(w.heater_power == 100);
    heater_control(&w, 355);
    CHECK(w.heater_power == 35);
    return 0;
}
