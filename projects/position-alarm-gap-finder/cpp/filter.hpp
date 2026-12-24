// Along-track position filter for a vehicle on a guideway, with the alarm that says "do not trust this position".
#pragma once
#include <algorithm>
#include <cmath>

struct Settings {
  double gate = 4.0;         // a fix further from the prediction than this many sigmas is thrown away
  double growth = 0.0;       // metres a second added to the claimed bound while only one position source is left
  double scaleLimit = 0.05;  // largest wheel correction that is still believable, as a share of speed
  double rejectTime = 1.0;   // seconds a source may be thrown away before the alarm
  double alertLimit = 1.0;   // metres; the position may not be further off than this without an alarm
  double timeToAlarm = 0.5;  // seconds the alarm may take
  double sigmas = 5.0;       // the claimed bound is this many sigmas wide
};

constexpr double kStep = 0.05;
constexpr double kUwbNoise = 0.10, kLidarNoise = 0.08, kOdoNoise = 0.05, kAccelNoise = 0.15, kScaleWalk = 0.0005;
constexpr double kAgreeTime = 1.0;  // both sources accepted within this time counts as two sources

enum Alarm { kNone = 0, kBound = 1, kUwbRejected = 2, kLidarRejected = 3, kWheelRejected = 4, kScale = 5 };

// State: position, speed, and the wheel sensor's scale error, which is learned while driving.
class Filter {
 public:
  explicit Filter(const Settings& s, double position, double speed) : set(s), x{position, speed, 0} {
    P[0][0] = 0.01;
    P[1][1] = 0.01;
    P[2][2] = 1e-6;
  }

  void predict(double accel) {
    const double dt = kStep;
    x[0] += x[1] * dt + 0.5 * accel * dt * dt;
    x[1] += accel * dt;
    double F[3][3] = {{1, dt, 0}, {0, 1, 0}, {0, 0, 1}}, A[3][3] = {}, B[3][3] = {};
    for (int i = 0; i < 3; i++)
      for (int j = 0; j < 3; j++)
        for (int k = 0; k < 3; k++) A[i][j] += F[i][k] * P[k][j];
    for (int i = 0; i < 3; i++)
      for (int j = 0; j < 3; j++)
        for (int k = 0; k < 3; k++) B[i][j] += A[i][k] * F[j][k];
    const double g[2] = {0.5 * dt * dt, dt}, q = kAccelNoise * kAccelNoise;
    for (int i = 0; i < 2; i++)
      for (int j = 0; j < 2; j++) B[i][j] += g[i] * g[j] * q;
    B[2][2] += kScaleWalk * kScaleWalk * dt;
    std::copy(&B[0][0], &B[0][0] + 9, &P[0][0]);
    time += dt;
  }

  bool wheel(double z) { return track(3, update(z - x[1] * (1 + x[2]), 0, 1 + x[2], x[1], kOdoNoise)); }
  bool uwb(double z) { return fix(0, z, kUwbNoise); }
  bool lidar(double z) { return fix(1, z, kLidarNoise); }

  double bound() const {
    const double agreed = std::min(lastAccepted[0], lastAccepted[1]);
    const double alone = std::max(0.0, time - agreed - kAgreeTime);
    return set.sigmas * std::sqrt(P[0][0]) + set.growth * alone;
  }

  Alarm alarm() const {
    if (rejected(0)) return kUwbRejected;
    if (rejected(1)) return kLidarRejected;
    if (rejected(3)) return kWheelRejected;
    if (std::fabs(x[2]) > set.scaleLimit) return kScale;
    return bound() > set.alertLimit ? kBound : kNone;
  }

  double position() const { return x[0]; }
  double variance() const { return P[0][0]; }
  double scale() const { return x[2]; }

  // One scalar measurement with row H = (h0, h1, h2). Returns false when the gate throws it away.
  bool update(double residual, double h0, double h1, double h2, double noise) {
    const double H[3] = {h0, h1, h2};
    double PH[3] = {}, S = noise * noise;
    for (int i = 0; i < 3; i++)
      for (int j = 0; j < 3; j++) PH[i] += P[i][j] * H[j];
    for (int i = 0; i < 3; i++) S += H[i] * PH[i];
    if (residual * residual > set.gate * set.gate * S) return false;
    for (int i = 0; i < 3; i++) x[i] += PH[i] / S * residual;
    for (int i = 0; i < 3; i++)
      for (int j = 0; j < 3; j++) P[i][j] -= PH[i] * PH[j] / S;
    return true;
  }

 private:
  bool fix(int source, double z, double noise) {
    const bool ok = track(source, update(z - x[0], 1, 0, 0, noise));
    if (ok) lastAccepted[source] = time;
    return ok;
  }
  bool track(int source, bool ok) {
    if (ok) firstRejected[source] = -1;
    else if (firstRejected[source] < 0) firstRejected[source] = time;
    return ok;
  }
  bool rejected(int source) const { return firstRejected[source] >= 0 && time - firstRejected[source] >= set.rejectTime - 1e-9; }

  Settings set;
  double x[3], P[3][3] = {};
  double time = 0, lastAccepted[2] = {0, 0}, firstRejected[4] = {-1, -1, -1, -1};
};
