#pragma once
#include <cstddef>
#include <string>
#include <vector>

namespace gaze {

struct Sample {
    double t_ms;
    double x_deg;
    double y_deg;
    bool valid;
};

enum class Event : int { Lost = 0, Fixation = 1, Saccade = 2 };

struct Config {
    double saccade_deg_per_s = 30.0;
    double window_ms = 2000.0;
    double min_rate_hz = 50.0;       // below this a saccade spans too few samples to time
    double max_lost_fraction = 0.30;
    double min_fixation_ms = 60.0;
};

struct Window {
    double start_ms;
    int samples;
    double rate_hz;
    double lost_fraction;
    int fixations;
    double mean_fixation_ms;
    int saccades;
    std::string state;    // empty when withheld
    std::string withheld; // empty when a state is reported
};

struct Result {
    std::vector<int> events;
    std::vector<Window> windows;
};

Result analyze(const std::vector<Sample>& samples, const Config& cfg);

}  // namespace gaze
