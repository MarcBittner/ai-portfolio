#include "warmer.h"

/* The sensor reports tenths of a degree. A value outside its range means it is broken. */
int read_temperature(int raw)
{
    if (raw < 0 || raw > SENSOR_MAX_TENTHS)
        return -1;
    return raw;
}

int filter_temperature(warmer_t *w, int tenths)
{
    int i, sum = 0;

    w->window[w->next] = tenths;
    w->next = (w->next + 1) % FILTER_N;
    if (w->filled < FILTER_N)
        w->filled += 1;
    for (i = 0; i < w->filled; i++)
        sum += w->window[i];
    return sum / w->filled;
}
