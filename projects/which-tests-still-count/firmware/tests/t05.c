#include "check.h"

int main(void)
{
    warmer_t w = {0};

    overtemp_stop(&w, 410);
    CHECK(w.stopped);
    CHECK(w.alarm == ALARM_HOT);
    return 0;
}
