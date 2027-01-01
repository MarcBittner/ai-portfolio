#include "check.h"

int main(void)
{
    CHECK(read_temperature(365) == 365);
    CHECK(read_temperature(-5) == -1);
    CHECK(read_temperature(1200) == -1);
    return 0;
}
