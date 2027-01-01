#include "check.h"

int main(void)
{
    warmer_t w = {0};
    int i;

    for (i = 0; i < 29; i++)
        flow_check(&w, 0);
    CHECK(w.alarm == ALARM_NONE);
    flow_check(&w, 0);
    CHECK(w.alarm == ALARM_FLOW);
    return 0;
}
