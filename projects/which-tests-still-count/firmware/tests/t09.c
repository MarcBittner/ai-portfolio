#include "check.h"

int main(void)
{
    warmer_t w = {0};

    air_check(&w, 1);
    air_check(&w, 1);
    CHECK(!w.stopped);
    air_check(&w, 1);
    CHECK(w.stopped);
    CHECK(w.alarm == ALARM_AIR);
    return 0;
}
