// Plain checks with numbers worked out by hand. Run by tests/test_cpp.py; prints one line for each check.
#include <cstdio>

#include "bench.hpp"

static int failed = 0;
static void check(const char* name, bool ok) {
  std::printf("%s %s\n", ok ? "ok" : "FAIL", name);
  failed += !ok;
}
static bool near(double a, double b, double e = 1e-9) { return std::fabs(a - b) < e; }

static std::vector<Sample> errors(std::initializer_list<double> es, double alarmAt = 1e9) {
  std::vector<Sample> run;
  double t = 0;
  for (double e : es) {
    t += 0.25;
    run.push_back({t, e, 0, t >= alarmAt ? kBound : kNone});
  }
  return run;
}

int main() {
  {
    // Variance 0.01 and noise 0.1 (variance 0.01) weigh the same: the estimate moves half of 0.2, the variance halves.
    Filter f(Settings{}, 0, 10);
    check("equal weights meet in the middle", f.update(0.2, 1, 0, 0, 0.1) && near(f.position(), 0.1) && near(f.variance(), 0.005));
  }
  {
    // S = 0.01 + 0.08 = 0.09, sigma 0.3, gate 4 sigmas = 1.2 m.
    Filter f(Settings{}, 0, 10);
    check("just outside the gate is thrown away", !f.update(1.21, 1, 0, 0, std::sqrt(0.08)) && near(f.position(), 0) && near(f.variance(), 0.01));
    check("just inside the gate is used", f.update(1.19, 1, 0, 0, std::sqrt(0.08)));
  }
  {
    // 10 m/s for 0.05 s. Variance: 0.01 + 0.05^2 * 0.01 + (0.5 * 0.05^2 * 0.15)^2.
    Filter f(Settings{}, 0, 10);
    f.predict(0);
    check("one step moves half a metre", near(f.position(), 0.5) && near(f.variance(), 0.01 + 0.000025 + 0.0001875 * 0.0001875));
  }
  {
    // Nothing accepted for 3 s: 1 s is allowed, so 2 s at 0.1 m/s add 0.2 m to five sigmas.
    Settings s;
    s.growth = 0.1;
    Filter f(s, 0, 10);
    for (int i = 0; i < 60; i++) f.predict(0);
    check("the bound grows while one source is left", near(f.bound(), 5 * std::sqrt(f.variance()) + 0.2, 1e-6));
  }
  {
    Settings s;  // limit 1.0 m, 0.5 s to alarm, samples each 0.25 s
    check("no error, no miss", !judge(errors({0.1, 0.9, 1.0, 0.2}), s).missed);
    check("over the limit for exactly 0.5 s is allowed", !judge(errors({0, 1.1, 1.2, 1.3, 0.5}), s).missed);
    check("over the limit for 0.75 s is a miss", judge(errors({0, 1.1, 1.2, 1.3, 1.4}), s).missed);
    check("the sign of the error does not matter", judge(errors({0, -1.1, -1.2, -1.3, -1.4}), s).missed);
    check("an alarm in time prevents the miss", !judge(errors({0, 1.1, 1.2, 1.3, 1.4}, 1.0), s).missed);
    check("coming back starts the clock again", !judge(errors({1.1, 1.1, 0.9, 1.1, 1.1}), s).missed);
    // A log from outside may have few lines: 4 s past the limit, and the next line is already the alarm.
    check("an alarm that comes too late is a miss", judge({{0, 0, 1, kNone}, {1, 2, 1, kNone}, {5, 2, 1, kBound}}, s).missed);
    check("an alarm exactly in time is not", !judge({{0, 0, 1, kNone}, {1, 2, 1, kNone}, {1.5, 2, 1, kBound}}, s).missed);
    const Verdict v = judge(errors({0, 0.4, 5, 5}, 0.75), s);
    check("errors after the alarm do not count", near(v.worst, 0.4) && near(v.alarmAt, 0.75));
  }
  {
    // No failures: 1 - 0.05^(1/n).
    check("0 of 299 shows at most 1%", near(rateCouldBe(0, 299), 1 - std::pow(0.05, 1 / 299.0), 1e-9) && rateCouldBe(0, 299) < 0.01);
    check("0 of 298 does not", rateCouldBe(0, 298) > 0.01);
    check("1 of 300 allows 1.57%", near(rateCouldBe(1, 300), 0.0157, 0.0001));
    check("all failed allows anything", near(rateCouldBe(5, 5), 1));
  }
  {
    const Settings s;
    const Scenario nominal;
    const auto a = drive(s, nominal, 7), b = drive(s, nominal, 7), c = drive(s, nominal, 8);
    check("the same seed gives the same run", near(a[900].error, b[900].error, 1e-15) && !near(a[900].error, c[900].error, 1e-15));
    check("a run is 60 s of 20 steps", a.size() == 1200 && near(a.back().t, 60));
  }
  std::printf("%d failed\n", failed);
  return failed != 0;
}
