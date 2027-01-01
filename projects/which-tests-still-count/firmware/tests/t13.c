#include "check.h"

int main(void)
{
    warmer_t w = {0};

    alarm_raise(&w, ALARM_FLOW);
    alarm_raise(&w, ALARM_AIR);
    alarm_raise(&w, ALARM_BATTERY);
    CHECK(w.alarm == ALARM_AIR);
    return 0;
}
