// The browser's way in: numbers go through one shared buffer, first the settings and the scenario, then the answer.
#include "bench.hpp"

constexpr int kRows = 100000;
static double io[kRows * 4];

static Settings settings() { return {io[0], io[1], io[2], io[3], io[4], io[5], io[6]}; }
static Scenario scenario() { return {static_cast<int>(io[7]), io[8], io[9], io[10], io[11], io[12]}; }
static void answer(const Verdict& v) {
  io[0] = v.missed;
  io[1] = v.alarmAt;
  io[2] = v.worst;
  io[3] = v.errorAtMiss;
}

extern "C" {
double* buffer() { return io; }
int max_rows() { return kRows; }

void run_batch(int runs, int first_seed, int stop_at_first) {
  const Batch b = batch(settings(), scenario(), runs, static_cast<uint32_t>(first_seed), stop_at_first);
  const double out[] = {double(b.runs), double(b.missed), double(b.alarms), b.p95, b.worst, b.meanAlarmDelay, double(b.worstSeed)};
  std::copy(out, out + 7, io);
}

// One run: four numbers of verdict, then a row of time, error, bound and alarm for each step.
int run_one(int seed) {
  const Settings set = settings();
  const auto run = drive(set, scenario(), static_cast<uint32_t>(seed));
  answer(judge(run, set));
  double* p = io + 4;
  for (const Sample& s : run) {
    *p++ = s.t;
    *p++ = s.error;
    *p++ = s.bound;
    *p++ = s.alarm;
  }
  return static_cast<int>(run.size());
}

// A log from outside, in the same rows, with the limit and the time to alarm in front.
void judge_log(int rows, double alert_limit, double time_to_alarm) {
  Settings set;
  set.alertLimit = alert_limit;
  set.timeToAlarm = time_to_alarm;
  std::vector<Sample> run(static_cast<size_t>(rows));
  for (int i = 0; i < rows; i++) run[i] = {io[i * 4], io[i * 4 + 1], io[i * 4 + 2], static_cast<int>(io[i * 4 + 3])};
  answer(judge(run, set));
}

double rate_could_be(int failures, int runs) { return rateCouldBe(failures, runs); }
}
