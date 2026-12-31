#include "bench/bench.hpp"

#include <algorithm>
#include <bit>

namespace bench {
namespace {

struct Range {
    std::size_t first, count;
};

Range chunk(std::size_t count, int parts, int i, bool drop_remainder) {
    const std::size_t base = count / parts, extra = drop_remainder ? 0 : count % parts;
    const auto u = static_cast<std::size_t>(i);
    return {u * base + std::min(u, extra), base + (u < extra ? 1 : 0)};
}

Schedule ring(int n, std::size_t count, Fault fault) {
    const bool drop = fault == Fault::remainder;
    Schedule s;
    for (int phase = 0; phase < 2; ++phase)
        for (int step = 0; step < n - 1; ++step) {
            std::vector<Msg> round;
            for (int r = 0; r < n; ++r) {
                const Range c = chunk(count, n, ((r - step + (phase ? 1 : 0)) % n + n) % n, drop);
                round.push_back({r, (r + 1) % n, c.first, c.count, phase == 0});
            }
            s.push_back(std::move(round));
        }
    return s;
}

// Ranks above the largest power of two hand their data to a neighbour first and get the result back last.
template <class Body>
Schedule folded(int n, std::size_t count, Fault fault, Body body) {
    const int p = static_cast<int>(std::bit_floor(static_cast<unsigned>(n))), extra = n - p;
    auto real = [&](int v) { return v < extra ? 2 * v : v + extra; };
    Schedule s;
    if (extra) {
        std::vector<Msg> in;
        for (int v = 0; v < extra; ++v) in.push_back({2 * v + 1, 2 * v, 0, count, true});
        s.push_back(std::move(in));
    }
    body(s, p, real);
    if (extra && fault != Fault::unfold) {
        std::vector<Msg> out;
        for (int v = 0; v < extra; ++v) out.push_back({2 * v, 2 * v + 1, 0, count, false});
        s.push_back(std::move(out));
    }
    return s;
}

Schedule doubling(int n, std::size_t count, Fault fault) {
    return folded(n, count, fault, [&](Schedule& s, int p, auto real) {
        for (int mask = 1; mask < p; mask <<= 1) {
            std::vector<Msg> round;
            for (int v = 0; v < p; ++v) round.push_back({real(v), real(v ^ mask), 0, count, true});
            s.push_back(std::move(round));
        }
    });
}

Schedule rabenseifner(int n, std::size_t count, Fault fault) {
    return folded(n, count, fault, [&](Schedule& s, int p, auto real) {
        const bool drop = fault == Fault::remainder;
        auto span = [&](int lo, int hi) {
            const Range a = chunk(count, p, lo, drop), b = chunk(count, p, hi - 1, drop);
            return Range{a.first, b.first + b.count - a.first};
        };
        std::vector<int> lo(p, 0), hi(p, p);
        for (int mask = p / 2; mask; mask >>= 1) {
            std::vector<Msg> round;
            for (int v = 0; v < p; ++v) {
                const int mid = (lo[v] + hi[v]) / 2;
                const Range give = (v & mask) ? span(lo[v], mid) : span(mid, hi[v]);
                round.push_back({real(v), real(v ^ mask), give.first, give.count, true});
                ((v & mask) ? lo[v] : hi[v]) = mid;
            }
            s.push_back(std::move(round));
        }
        for (int mask = 1; mask < p; mask <<= 1) {
            std::vector<Msg> round;
            for (int v = 0; v < p; ++v) {
                const Range have = span(lo[v], hi[v]);
                round.push_back({real(v), real(v ^ mask), have.first, have.count, false});
            }
            s.push_back(std::move(round));
            for (int v = 0; v < p; ++v) {
                const int width = hi[v] - lo[v];
                ((v & mask) ? lo[v] : hi[v]) += (v & mask) ? -width : width;
            }
        }
    });
}

Schedule tree(int n, std::size_t count) {
    Schedule s;
    for (int mask = 1; mask < n; mask <<= 1) {
        std::vector<Msg> round;
        for (int r = mask; r < n; r += 2 * mask) round.push_back({r, r - mask, 0, count, true});
        s.push_back(std::move(round));
    }
    for (int mask = static_cast<int>(std::bit_floor(static_cast<unsigned>(n - 1))); mask; mask >>= 1) {
        std::vector<Msg> round;
        for (int r = mask; r < n; r += 2 * mask) round.push_back({r - mask, r, 0, count, false});
        s.push_back(std::move(round));
    }
    return s;
}

}

Schedule schedule(Algo algo, int ranks, std::size_t count, Fault fault) {
    switch (algo) {
        case Algo::ring: return ring(ranks, count, fault);
        case Algo::doubling: return doubling(ranks, count, fault);
        case Algo::rabenseifner: return rabenseifner(ranks, count, fault);
        case Algo::tree: return tree(ranks, count);
    }
    return {};
}

Check verify(Algo algo, int ranks, std::size_t count, Fault fault) {
    // large buffers are shortened, keeping the remainder that chunking bugs depend on
    constexpr std::size_t kCap = 4096;
    if (count > kCap) count = kCap - kCap % ranks + count % ranks;
    Check out;
    out.elements = count;
    std::vector<std::vector<std::int64_t>> data(ranks, std::vector<std::int64_t>(count));
    std::vector<std::int64_t> want(count, 0);
    for (int r = 0; r < ranks; ++r)
        for (std::size_t i = 0; i < count; ++i) {
            data[r][i] = (r + 1) * 1000 + static_cast<std::int64_t>(i % 97);
            want[i] += data[r][i];
        }
    std::vector<std::int64_t> wire;
    for (const auto& round : schedule(algo, ranks, count, fault)) {
        // every send in a round reads the data as it was before the round
        wire.clear();
        for (const Msg& m : round)
            wire.insert(wire.end(), data[m.src].begin() + m.first, data[m.src].begin() + m.first + m.count);
        std::size_t at = 0;
        for (const Msg& m : round)
            for (std::size_t i = 0; i < m.count; ++i, ++at) {
                auto& cell = data[m.dst][m.first + i];
                cell = m.reduce ? cell + wire[at] : wire[at];
            }
    }
    for (int r = 0; r < ranks; ++r) {
        const auto diff = std::ranges::mismatch(data[r], want);
        if (diff.in1 == data[r].end()) continue;
        if (out.ok) {
            out.first_wrong = static_cast<std::size_t>(diff.in1 - data[r].begin());
            out.expected = *diff.in2;
            out.got = *diff.in1;
        }
        out.ok = false;
        out.wrong_ranks.push_back(r);
    }
    return out;
}

Repro smallest_failure(Algo algo, Fault fault) {
    for (int n = kMinRanks; n <= 16; ++n)
        for (std::size_t c = 1; c <= 64; ++c)
            if (!verify(algo, n, c, fault).ok) return {true, n, c};
    return {};
}

const char* name(Algo a) {
    constexpr const char* n[] = {"ring", "recursive-doubling", "rabenseifner", "binomial-tree"};
    return n[static_cast<int>(a)];
}

const char* name(Fault f) {
    constexpr const char* n[] = {"none", "remainder", "unfold", "slow-link", "late-rank"};
    return n[static_cast<int>(f)];
}

}
