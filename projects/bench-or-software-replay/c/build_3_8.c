/* Build 3.8: as 3.7, but B's first command leaves 0.2 ms sooner. */
#include "takeover.h"

int fc_sends(int32_t *at_us, int32_t *kinds) {
    at_us[0] = 1000;
    kinds[0] = SIGN_OF_LIFE;
    at_us[1] = 1600;
    kinds[1] = VALVE_COMMAND;
    return 2;
}

int fc_look(fc_state *state, int heard_sign_of_life) {
    if (state->in_command) {
        return 1;
    }
    state->missed = heard_sign_of_life ? 0 : state->missed + 1;
    if (state->missed >= 3) {
        state->in_command = 1;
    }
    return state->in_command;
}

int32_t fc_look_at_us(void) { return 5000; }
int32_t fc_command_delay_us(void) { return 300; }
