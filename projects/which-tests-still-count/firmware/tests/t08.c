#include "check.h"

int main(void)
{
    CHECK(battery_minutes(12300) == 60);
    CHECK(battery_minutes(11500) == 15);
    CHECK(battery_minutes(10000) == 0);
    return 0;
}
