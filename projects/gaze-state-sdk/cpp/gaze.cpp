#include "gaze.hpp"

#include <algorithm>
#include <cmath>

namespace gaze {

namespace {

// I-VT: velocity threshold classification (Salvucci & Goldberg, 2000).
std::vector<int> classify(const std::vector<Sample>& s, const Config& cfg) {
    std::vector<int> ev(s.size(), static_cast<int>(Event::Lost));
    for (std::size_t i = 0; i < s.size(); ++i) {
        if (!s[i].valid) continue;
        Event e = Event::Fixation;
        if (i > 0 && s[i - 1].valid) {
            const double dt = (s[i].t_ms - s[i - 1].t_ms) / 1000.0;
            const double dx = s[i].x_deg - s[i - 1].x_deg;
            const double dy = s[i].y_deg - s[i - 1].y_deg;
            if (dt > 0 && std::sqrt(dx * dx + dy * dy) / dt > cfg.saccade_deg_per_s) e = Event::Saccade;
        }
        ev[i] = static_cast<int>(e);
    }
    return ev;
}

Window summarize(const std::vector<Sample>& s, const std::vector<int>& ev, std::size_t from,
                 std::size_t to, double start_ms, const Config& cfg) {
    Window w{start_ms, static_cast<int>(to - from), 0.0, 0.0, 0, 0.0, 0, "", ""};
    w.rate_hz = w.samples / (cfg.window_ms / 1000.0);
    int lost = 0;
    double fixation_total = 0.0;
    std::size_t i = from;
    while (i < to) {
        std::size_t j = i;
        while (j < to && ev[j] == ev[i]) ++j;
        if (ev[i] == static_cast<int>(Event::Lost)) {
            lost += static_cast<int>(j - i);
        } else if (ev[i] == static_cast<int>(Event::Saccade)) {
            ++w.saccades;
        } else {
            const double ms = s[j - 1].t_ms - s[i].t_ms;
            if (ms >= cfg.min_fixation_ms) {
                ++w.fixations;
                fixation_total += ms;
            }
        }
        i = j;
    }
    w.lost_fraction = w.samples ? static_cast<double>(lost) / w.samples : 1.0;
    w.mean_fixation_ms = w.fixations ? fixation_total / w.fixations : 0.0;

    if (w.rate_hz < cfg.min_rate_hz) {
        w.withheld = "sample rate too low";
    } else if (w.lost_fraction > cfg.max_lost_fraction) {
        w.withheld = "too much signal lost";
    } else if (w.fixations == 0) {
        w.withheld = "no stable fixation";
    } else if (w.mean_fixation_ms >= 320.0) {
        w.state = "sustained attention";
    } else if (w.saccades / (cfg.window_ms / 1000.0) >= 5.5) {
        w.state = "visual search";
    } else {
        w.state = "reading-like";
    }
    return w;
}

}  // namespace

Result analyze(const std::vector<Sample>& samples, const Config& cfg) {
    Result r;
    r.events = classify(samples, cfg);
    if (samples.empty()) return r;
    const double t0 = samples.front().t_ms;
    std::size_t from = 0;
    for (int k = 0; from < samples.size(); ++k) {
        const double start = t0 + k * cfg.window_ms;
        std::size_t to = from;
        while (to < samples.size() && samples[to].t_ms < start + cfg.window_ms) ++to;
        // A trailing partial window would understate the sample rate.
        if (to == samples.size() && samples.back().t_ms < start + 0.9 * cfg.window_ms) break;
        r.windows.push_back(summarize(samples, r.events, from, to, start, cfg));
        from = to;
    }
    return r;
}

}  // namespace gaze
