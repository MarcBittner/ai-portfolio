// Drives the filter through a scenario with a known true position, and judges what it claimed.
#pragma once
#include <cstdint>
#include <vector>

#include "filter.hpp"

enum Fault { kNoFault = 0, kUwbDrift = 1, kUwbJump = 2, kWheelSlip = 3, kLidarWrongBay = 4 };

struct Scenario {
  int fault = kNoFault;
  double size = 0;       // drift: m/s, jump and wrong bay: m, slip: share of speed
  double start = 22;     // s
  double length = 26;    // s
  double gapStart = 20;  // s, stretch where the lidar finds nothing to match
  double gapLength = 12;
};

constexpr double kRunTime = 60;
constexpr double kWheelSpread = 0.001;  // how much a calibrated wheel still differs, as a share of speed

struct Sample {
  double t, error, bound;
  int alarm;
};

struct Verdict {
  bool missed = false;     // off by more than the limit, for longer than allowed, with no alarm
  double alarmAt = -1;     // s
  double worst = 0;        // largest error before the alarm
  double errorAtMiss = 0;  // error when the time to alarm ran out
};

inline Verdict judge(const std::vector<Sample>& run, const Settings& set) {
  Verdict v;
  double over = -1;
  for (const Sample& s : run) {
    if (s.alarm != kNone) {
      v.alarmAt = s.t;
      return v;  // the vehicle stops here; what the position does afterwards is another requirement
    }
    const double e = std::fabs(s.error);
    v.worst = std::max(v.worst, e);
    if (e <= set.alertLimit) {
      over = -1;
      continue;
    }
    if (over < 0) over = s.t;
    if (!v.missed && s.t - over > set.timeToAlarm + 1e-9) {
      v.missed = true;
      v.errorAtMiss = e;
    }
  }
  return v;
}

// Own generator: std::normal_distribution may differ between compilers, and a failing run must come back everywhere.
class Random {
 public:
  explicit Random(uint32_t seed) : state(seed * 0x9E3779B97F4A7C15ull + 0x2545F4914F6CDD1Dull) {}
  double uniform() {
    state ^= state >> 12;
    state ^= state << 25;
    state ^= state >> 27;
    return static_cast<double>((state * 0x2545F4914F6CDD1Dull) >> 11) / 9007199254740992.0;
  }
  double normal(double sigma) {
    const double r = std::sqrt(-2 * std::log(1 - uniform()));
    return sigma * r * std::cos(6.283185307179586 * uniform());
  }

 private:
  uint64_t state;
};

inline std::vector<Sample> drive(const Settings& set, const Scenario& sc, uint32_t seed) {
  Random rng(seed);
  const double scale = rng.normal(kWheelSpread), wave = rng.uniform() * 6.283185307179586;
  double s = 0, v = 10;
  Filter f(set, s + rng.normal(0.1), v);
  std::vector<Sample> out;
  const int steps = static_cast<int>(kRunTime / kStep + 0.5);
  out.reserve(steps);
  for (int i = 1; i <= steps; i++) {
    const double t = i * kStep;
    const double a = 0.6 * std::sin(0.35 * t + wave);
    s += v * kStep + 0.5 * a * kStep * kStep;
    v += a * kStep;
    const bool on = sc.fault != kNoFault && t >= sc.start && t < sc.start + sc.length;
    f.predict(a + rng.normal(0.1));
    f.wheel(v * (1 + scale) * (on && sc.fault == kWheelSlip ? 1 - sc.size : 1) + rng.normal(kOdoNoise));
    if (i % 2 == 0) {
      double bias = 0;
      if (on && sc.fault == kUwbDrift) bias = sc.size * (t - sc.start);
      if (on && sc.fault == kUwbJump) bias = sc.size;
      f.uwb(s + bias + rng.normal(kUwbNoise));
    }
    if (i % 4 == 0 && !(t >= sc.gapStart && t < sc.gapStart + sc.gapLength))
      f.lidar(s + (on && sc.fault == kLidarWrongBay ? sc.size : 0) + rng.normal(kLidarNoise));
    out.push_back({t, f.position() - s, f.bound(), f.alarm()});
  }
  return out;
}

struct Batch {
  int runs = 0, missed = 0, alarms = 0;
  double p95 = 0, worst = 0, meanAlarmDelay = 0;
  uint32_t worstSeed = 0;
};

// stopAtFirst ends at the first missed alarm, or without a fault at the first alarm: enough to know that settings fail.
inline Batch batch(const Settings& set, const Scenario& sc, int runs, uint32_t firstSeed, bool stopAtFirst = false) {
  Batch b;
  std::vector<double> errors;
  double delay = 0;
  for (int i = 0; i < runs; i++) {
    const uint32_t seed = firstSeed + static_cast<uint32_t>(i);
    const auto run = drive(set, sc, seed);
    const Verdict v = judge(run, set);
    b.runs++;
    b.missed += v.missed;
    if (v.alarmAt >= 0) {
      b.alarms++;
      delay += v.alarmAt - sc.start;
    }
    if (i == 0 || v.worst > b.worst) {
      b.worst = v.worst;
      b.worstSeed = seed;
    }
    if (stopAtFirst && (v.missed || (sc.fault == kNoFault && v.alarmAt >= 0))) break;
    for (size_t k = 0; k < run.size(); k += 10) errors.push_back(std::fabs(run[k].error));
  }
  if (b.alarms) b.meanAlarmDelay = delay / b.alarms;
  if (!errors.empty()) {
    const size_t at = std::min(errors.size() - 1, static_cast<size_t>(std::ceil(0.95 * errors.size())) - 1);
    std::nth_element(errors.begin(), errors.begin() + at, errors.end());
    b.p95 = errors[at];
  }
  return b;
}

// The highest true rate that would still give this few failures in 5% of cases (exact binomial, one-sided 95%).
inline double rateCouldBe(int failures, int runs) {
  if (runs <= 0 || failures >= runs) return 1;
  double lo = 0, hi = 1;
  for (int i = 0; i < 60; i++) {
    const double p = (lo + hi) / 2;
    double sum = 0;
    for (int k = 0; k <= failures; k++)
      sum += std::exp(std::lgamma(runs + 1.0) - std::lgamma(k + 1.0) - std::lgamma(runs - k + 1.0) + k * std::log(p) + (runs - k) * std::log1p(-p));
    (sum > 0.05 ? lo : hi) = p;
  }
  return hi;
}
