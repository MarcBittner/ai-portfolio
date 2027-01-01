#include "check.h"

int main(void)
{
    warmer_t w = {0};

    pause_run(&w);
    pause_tick(&w);
    CHECK(resume_run(&w, 360) == 1);
    CHECK(!w.paused);
    return 0;
}
