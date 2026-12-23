#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <chrono>
#include <cmath>
#include <stdexcept>
#include <tuple>

#include "gaze.hpp"

namespace py = pybind11;

PYBIND11_MODULE(_core, m) {
    py::class_<gaze::Window>(m, "Window")
        .def_readonly("start_ms", &gaze::Window::start_ms)
        .def_readonly("samples", &gaze::Window::samples)
        .def_readonly("rate_hz", &gaze::Window::rate_hz)
        .def_readonly("lost_fraction", &gaze::Window::lost_fraction)
        .def_readonly("fixations", &gaze::Window::fixations)
        .def_readonly("mean_fixation_ms", &gaze::Window::mean_fixation_ms)
        .def_readonly("saccades", &gaze::Window::saccades)
        .def_readonly("state", &gaze::Window::state)
        .def_readonly("withheld", &gaze::Window::withheld);

    m.def("analyze", [](const std::vector<std::tuple<double, double, double, bool>>& raw) {
        std::vector<gaze::Sample> samples;
        samples.reserve(raw.size());
        double last = -INFINITY;
        for (const auto& [t, x, y, valid] : raw) {
            if (!std::isfinite(t) || t <= last) throw std::invalid_argument("timestamps must increase");
            if (valid && (!std::isfinite(x) || !std::isfinite(y)))
                throw std::invalid_argument("a valid sample needs finite coordinates");
            last = t;
            samples.push_back({t, x, y, valid});
        }
        if (!samples.empty() && samples.back().t_ms - samples.front().t_ms > 600000.0)
            throw std::invalid_argument("recording longer than 10 minutes");
        const auto begin = std::chrono::steady_clock::now();
        const gaze::Result r = gaze::analyze(samples, gaze::Config{});
        const auto end = std::chrono::steady_clock::now();
        const double micros = std::chrono::duration<double, std::micro>(end - begin).count();
        return py::make_tuple(r.events, r.windows, micros);
    });
}
