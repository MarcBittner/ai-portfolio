/* A made-up bedside fluid warmer. Every number here is made up, none is a clinical limit.
 * Temperatures are in tenths of a degree, times in milliseconds. */
#ifndef WARMER_H
#define WARMER_H

#define TICK_MS 100
#define TARGET_TENTHS 370
#define OVERTEMP_TENTHS 410
#define SENSOR_MAX_TENTHS 1000
#define FILTER_N 4
#define AIR_STOP_MS 300
#define NO_FLOW_MS 3000
#define LONG_PAUSE_MS 300000
#define LOW_BATTERY_MIN 20

enum alarm { ALARM_NONE, ALARM_AIR, ALARM_HOT, ALARM_SENSOR, ALARM_HEATER, ALARM_FLOW, ALARM_BATTERY, ALARM_CHECK };

typedef struct {
    int raw_temp;
    int heater_ok;
    int air;
    int pulses;
    int battery_mv;
    int pause_button;
} sim_t;

typedef struct {
    int started;
    int stopped;
    int paused;
    int heater_power;
    int window[FILTER_N];
    int next;
    int filled;
    int air_ms;
    int quiet_ms;
    int pause_ms;
    int restarts;
    enum alarm alarm;
} warmer_t;

int read_temperature(int raw);
int filter_temperature(warmer_t *w, int tenths);
void heater_control(warmer_t *w, int tenths);
void overtemp_stop(warmer_t *w, int tenths);
void air_check(warmer_t *w, int air);
void flow_check(warmer_t *w, int pulses);
void pause_run(warmer_t *w);
void pause_tick(warmer_t *w);
int resume_run(warmer_t *w, int tenths);
int self_test(warmer_t *w, const sim_t *s);
void alarm_raise(warmer_t *w, enum alarm kind);
int battery_minutes(int millivolts);
void battery_check(warmer_t *w, int millivolts);
void device_step(warmer_t *w, const sim_t *s);

#endif
