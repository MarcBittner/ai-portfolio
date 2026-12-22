/* A 1.0 integrator's program: two bursts of sound must come back as two utterances. */
#include <stdio.h>
#include "evsdk.h"

static int ends;
static void on_event(const evsdk_event *e, void *user) { (void)user; if (e->type == 3) ++ends; }

int main(void) {
    static int16_t pcm[16000 * 3];
    for (int i = 0; i < 16000 * 3; ++i) {
        int second_tenth = i / 1600;
        int loud = (second_tenth >= 3 && second_tenth < 10) || (second_tenth >= 18 && second_tenth < 25);
        pcm[i] = loud ? ((i / 40) % 2 ? 6000 : -6000) : 0;
    }
    evsdk_config config = {sizeof config, 16000, 300};
    evsdk_session *s = 0;
    if (evsdk_create(&config, &s) || evsdk_start(s, on_event, 0) || evsdk_feed(s, pcm, 16000 * 3) || evsdk_stop(s)) {
        puts("call failed");
        return 1;
    }
    evsdk_destroy(s);
    printf("utterances=%d expected=2\n", ends);
    return ends == 2 ? 0 : 1;
}
