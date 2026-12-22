#include "protocol.h"

#ifndef KP
#define KP 0.012
#endif
#ifndef KI
#define KI 0.06
#endif
#ifndef CURRENT_LIMIT_A
#define CURRENT_LIMIT_A 40.0
#endif
#ifndef DUTY_SLEW_PER_S
#define DUTY_SLEW_PER_S 2.0
#endif
#ifndef ANTI_WINDUP
#define ANTI_WINDUP 1
#endif

static double integral;
static double limit_scale = 1.0;
static double last_duty;

void motor_reset(void) {
    integral = 0.0;
    limit_scale = 1.0;
    last_duty = 0.0;
}

/* returns PWM duty in [0, 1] */
double motor_step(double target, double speed, double current, double dt) {
    double err, duty;
    if (target > MAX_SPEED_RAD_S) target = MAX_SPEED_RAD_S;
    err = target - speed;
    integral += KI * err * dt;
#if ANTI_WINDUP
    if (integral > 1.0) integral = 1.0;
    if (integral < 0.0) integral = 0.0;
#endif
    if (current > CURRENT_LIMIT_A) limit_scale *= 0.93;
    else if (limit_scale < 1.0) limit_scale += 0.5 * dt;
    if (limit_scale > 1.0) limit_scale = 1.0;
    duty = KP * err + integral;
    if (duty > 1.0) duty = 1.0;
    if (duty < 0.0) duty = 0.0;
    duty *= limit_scale;
    if (duty > last_duty + DUTY_SLEW_PER_S * dt) duty = last_duty + DUTY_SLEW_PER_S * dt;
    last_duty = duty;
    return duty;
}
