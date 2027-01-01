#include "check.h"

int main(void)
{
    warmer_t w = {0};

    overtemp_stop(&w, 405);
    CHECK(!w.stopped);
    return 0;
}
