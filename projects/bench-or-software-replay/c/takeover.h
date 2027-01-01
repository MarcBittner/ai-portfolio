/* The two flight computers of one build. Times are microseconds inside the 10 ms cycle. */
#include <stdint.h>

#define SIGN_OF_LIFE 1
#define VALVE_COMMAND 2

typedef struct {
    int32_t missed;
    int32_t in_command;
} fc_state;

/* Computer A: what it sends in every cycle. Returns the number of messages. */
int fc_sends(int32_t *at_us, int32_t *kinds);
/* Computer B: one look per cycle. Returns 1 while B is in command. */
int fc_look(fc_state *state, int heard_sign_of_life);
int32_t fc_look_at_us(void);
int32_t fc_command_delay_us(void);
