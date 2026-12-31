#include "bench/bench.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace bench {
namespace {

// made-up round numbers for a fast fabric, in microseconds and bytes per microsecond
constexpr double kLatency = 1.2, kOverhead = 0.3, kWire = 12000, kCopy = 9000, kReduce = 15000;
constexpr double kSlowFactor = 4, kLateUs = 400;
constexpr std::size_t kSpanCap = 6000;

double median(std::vector<double> v) {
    std::ranges::sort(v);
    return v[v.size() / 2];
}

std::string num(double v) {
    char b[32];
    std::snprintf(b, sizeof b, v < 10 ? "%.1f" : "%.0f", v);
    return b;
}

}

Timing simulate(const Config& cfg) {
    const std::size_t count = cfg.bytes / kElem;
    const Schedule rounds = schedule(cfg.algo, cfg.ranks, count, cfg.fault);
    Timing t;
    t.rounds = static_cast<int>(rounds.size());
    t.wait_us.assign(cfg.ranks, 0);
    std::vector<double> clock(cfg.ranks, 0);
    if (cfg.fault == Fault::late_rank) clock[cfg.bad_rank] = kLateUs;

    auto span = [&](int rank, double a, double b, char kind) {
        if (b <= a) return;
        if (kind == 'w') t.wait_us[rank] += b - a;
        if (t.spans.size() < kSpanCap) t.spans.push_back({rank, a, b, kind});
    };
    for (const auto& round : rounds) {
        std::vector<double> next = clock;
        for (const Msg& m : round) {
            const std::uint64_t bytes = m.count * kElem;
            if (!bytes) continue;
            const bool slow = cfg.fault == Fault::slow_link && (m.src == cfg.bad_rank || m.dst == cfg.bad_rank);
            const double wire = static_cast<double>(bytes) / (slow ? kWire / kSlowFactor : kWire);
            const bool eager = bytes <= cfg.eager;
            const double reduce = m.reduce ? static_cast<double>(bytes) / kReduce : 0;
            double sent, start, arrived;
            if (eager) {
                start = clock[m.src];
                sent = start + kOverhead + wire;
                arrived = sent + kLatency;
            } else {
                start = std::max(clock[m.src], clock[m.dst]) + kOverhead + 2 * kLatency;
                sent = arrived = start + wire + kLatency;
                span(m.src, clock[m.src], start, 'w');
                ++t.rendezvous;
            }
            span(m.src, start, sent, 'x');
            const double free = std::max(clock[m.dst], arrived);
            const double done = free + (eager ? static_cast<double>(bytes) / kCopy : 0) + reduce;
            span(m.dst, clock[m.dst], arrived, 'w');
            span(m.dst, free, done, 'c');
            next[m.src] = std::max(next[m.src], sent);
            next[m.dst] = std::max(next[m.dst], done);
            ++t.messages;
            t.wire_bytes += bytes;
            t.trace.push_back({m.src, m.dst, bytes, clock[m.src], clock[m.dst], wire});
        }
        clock = std::move(next);
    }
    t.total_us = *std::ranges::max_element(clock);
    return t;
}

std::vector<std::string> diagnose(const std::vector<Record>& trace, int ranks) {
    std::vector<double> best(ranks, 0), first(ranks, -1);
    for (const Record& r : trace) {
        const double rate = static_cast<double>(r.bytes) / r.wire_us;
        best[r.src] = std::max(best[r.src], rate);
        best[r.dst] = std::max(best[r.dst], rate);
        if (first[r.src] < 0) first[r.src] = r.posted_src;
        if (first[r.dst] < 0) first[r.dst] = r.posted_dst;
    }
    std::vector<std::string> out;
    std::vector<double> rates, starts;
    for (int r = 0; r < ranks; ++r) {
        if (best[r] > 0) rates.push_back(best[r]);
        if (first[r] >= 0) starts.push_back(first[r]);
    }
    if (rates.empty()) return out;
    const double top = *std::ranges::max_element(rates), usual = median(starts);
    std::vector<int> slow;
    for (int r = 0; r < ranks; ++r)
        if (best[r] > 0 && best[r] < top / 1.5) slow.push_back(r);
    if (slow.size() == 1)
        out.push_back("Rank " + std::to_string(slow[0]) + " never moved data faster than " +
                      num(best[slow[0]] / 1000) + " GB/s; others reached " + num(top / 1000) +
                      " GB/s. Check that rank's link.");
    else if (!slow.empty())
        out.push_back(std::to_string(slow.size()) + " ranks never reached the best rate seen. The trace cannot "
                      "single out one end; rerun with more ranks or another algorithm.");
    for (int r = 0; r < ranks; ++r)
        if (first[r] >= 0 && first[r] > usual + 50)
            out.push_back("Rank " + std::to_string(r) + " posted its first operation " + num(first[r] - usual) +
                          " µs after the median rank. Look for CPU noise or pinning on that host.");
    // a two-rank job has no majority to compare a start time against
    if (ranks == 2 && std::abs(first[0] - first[1]) > 50)
        out.push_back("The two ranks started " + num(std::abs(first[0] - first[1])) + " µs apart.");
    return out;
}

}
