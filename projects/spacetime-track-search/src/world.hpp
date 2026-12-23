#pragma once
#include <array>
#include <cmath>
#include <cstdint>
#include <map>
#include <set>
#include <unordered_map>
#include <utility>
#include <vector>

#include "engine.hpp"

namespace sts {

inline constexpr std::int32_t kWidth = 80'000, kHeight = 60'000;
inline constexpr std::uint32_t kDays = 7;
inline constexpr std::uint32_t kReport = 24;  // ticks between reports: 4 minutes

// splitmix64: the same invented data on every machine and compiler.
struct Rng {
    std::uint64_t state;
    std::uint64_t next() {
        std::uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    std::int32_t below(std::int32_t n) { return std::int32_t(next() % std::uint64_t(n)); }
};

struct Rendezvous {
    std::uint32_t a, b, start, ticks;
    std::int32_t x, y;
};

inline constexpr std::uint32_t tick(std::uint32_t day, std::uint32_t hour, std::uint32_t minute = 0) {
    return (day - 1) * kTicksPerDay + (hour * 60 + minute) * 6;
}

// The meetings the search should find. They link into one chain across three nights.
inline const std::array<Rendezvous, 6> kPlanted{{
    {17, 242, tick(3, 1), 360, 22'000, 41'000},
    {242, 101, tick(3, 4), 270, 26'500, 38'500},
    {101, 355, tick(4, 2), 330, 57'000, 17'000},
    {17, 63, tick(4, 23), 300, 24'000, 43'500},
    {63, 355, tick(5, 3), 240, 55'000, 19'500},
    {242, 198, tick(6, 0), 390, 41'000, 30'000},
}};

// Each vessel sails from waypoint to waypoint and reports its position every four minutes.
inline std::vector<Obs> make_world(std::uint32_t vessels = 400, std::uint64_t seed = 7) {
    const std::uint32_t reports = kDays * kTicksPerDay / kReport;
    std::vector<Obs> rows;
    rows.reserve(std::size_t(vessels) * reports);
    for (std::uint32_t v = 0; v < vessels; ++v) {
        Rng rng{seed * 1'000'003 + v};
        double x = rng.below(kWidth), y = rng.below(kHeight), tx = x, ty = y, speed = 0;
        const std::uint32_t phase = std::uint32_t(rng.below(kReport));
        for (std::uint32_t r = 0; r < reports; ++r) {
            const std::uint32_t t = r * kReport + phase;
            const double dx = tx - x, dy = ty - y, left = std::hypot(dx, dy);
            if (left <= speed) {
                x = tx, y = ty;
                tx = rng.below(kWidth), ty = rng.below(kHeight);
                speed = 600 + rng.below(1400);
            } else {
                x += dx / left * speed, y += dy / left * speed;
            }
            double px = x + rng.below(41) - 20, py = y + rng.below(41) - 20;
            for (const auto& m : kPlanted) {
                if ((m.a != v && m.b != v) || t < m.start || t >= m.start + m.ticks) continue;
                px = m.x + rng.below(41) - 20, py = m.y + rng.below(41) - 20;
                x = m.x, y = m.y;
            }
            rows.push_back({std::clamp(std::int32_t(px), 0, kWidth - 1), std::clamp(std::int32_t(py), 0, kHeight - 1), t, v});
        }
    }
    return rows;
}

struct Meeting {
    std::uint32_t a, b;
    std::uint32_t windows;  // separate 10-minute windows in which the two were close
    std::uint32_t first, last;
    std::int32_t x, y;
};

inline constexpr std::uint32_t kWindow = 60;  // ticks: 10 minutes

// Pairs within `metres` of each other in at least `min_windows` time windows, most often first.
// Records are hashed into (window, cell) buckets, so only neighbours are compared.
inline std::vector<Meeting> find_meetings(const std::vector<Obs>& rows, std::int32_t metres, std::uint32_t min_windows) {
    auto cell_key = [](std::uint32_t w, std::int32_t cx, std::int32_t cy) {
        return std::uint64_t(w) << 40 | std::uint64_t(cx + 1) << 20 | std::uint64_t(cy + 1);
    };
    std::unordered_map<std::uint64_t, std::vector<std::uint32_t>> cells;
    cells.reserve(rows.size());
    std::map<std::pair<std::uint32_t, std::uint32_t>, std::set<std::uint32_t>> seen;
    std::map<std::pair<std::uint32_t, std::uint32_t>, Meeting> found;
    for (std::uint32_t i = 0; i < rows.size(); ++i) {
        const Obs& o = rows[i];
        const std::uint32_t w = o.t / kWindow;
        const std::int32_t cx = o.x / metres, cy = o.y / metres;
        for (std::int32_t nx = cx - 1; nx <= cx + 1; ++nx)
            for (std::int32_t ny = cy - 1; ny <= cy + 1; ++ny) {
                const auto hit = cells.find(cell_key(w, nx, ny));
                if (hit == cells.end()) continue;
                for (const std::uint32_t j : hit->second) {
                    const Obs& p = rows[j];
                    const std::int64_t dx = o.x - p.x, dy = o.y - p.y;
                    if (p.id == o.id || dx * dx + dy * dy > std::int64_t(metres) * metres) continue;
                    const std::pair pair{std::min(o.id, p.id), std::max(o.id, p.id)};
                    seen[pair].insert(w);
                    const std::uint32_t from = std::min(o.t, p.t), to = std::max(o.t, p.t);
                    auto [m, added] = found.try_emplace(pair, Meeting{pair.first, pair.second, 0, from, to, o.x, o.y});
                    if (!added) m->second.first = std::min(m->second.first, from), m->second.last = std::max(m->second.last, to);
                }
            }
        cells[cell_key(w, cx, cy)].push_back(i);
    }
    std::vector<Meeting> out;
    for (auto& [pair, m] : found) {
        m.windows = std::uint32_t(seen[pair].size());
        if (m.windows >= min_windows) out.push_back(m);
    }
    std::ranges::sort(out, [](const Meeting& l, const Meeting& r) {
        return std::tie(r.windows, l.first, l.a) < std::tie(l.windows, r.first, r.a);
    });
    return out;
}

}  // namespace sts
