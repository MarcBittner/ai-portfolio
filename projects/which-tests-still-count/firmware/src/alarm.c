#include "warmer.h"

/* How urgent each alarm is, in the order of enum alarm. */
static const int URGENCY[] = {0, 7, 6, 5, 4, 3, 2, 1};

void alarm_raise(warmer_t *w, enum alarm kind)
{
    if (URGENCY[kind] > URGENCY[w->alarm])
        w->alarm = kind;
}
