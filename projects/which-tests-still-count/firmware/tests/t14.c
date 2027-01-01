#include "check.h"

int main(void)
{
    warmer_t w = {0};

    battery_check(&w, 11900);
    CHECK(w.alarm == ALARM_NONE);
    battery_check(&w, 11500);
    CHECK(w.alarm == ALARM_BATTERY);
    return 0;
}
