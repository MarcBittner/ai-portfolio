#include "check.h"

int main(void)
{
    warmer_t w = {0};
    int i;

    for (i = 0; i < 4; i++)
        filter_temperature(&w, 360);
    CHECK(filter_temperature(&w, 440) == 380);
    return 0;
}
