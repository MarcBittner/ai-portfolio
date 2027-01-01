#include "check.h"

int main(void)
{
    warmer_t w = {0};

    pause_run(&w);
    CHECK(resume_run(&w, 415) == 0);
    CHECK(w.paused);
    return 0;
}
