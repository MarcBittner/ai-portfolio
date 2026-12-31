#include "bench/bench.hpp"

#include <cstdio>
#include <string>

using namespace bench;

static int failures = 0;
#define CHECK(x) \
    do { \
        if (!(x)) { \
            std::printf("FAIL line %d: %s\n", __LINE__, #x); \
            ++failures; \
        } \
    } while (0)

int main() {
    for (const Algo a : kAlgos)
        for (int n = kMinRanks; n <= kMaxRanks; ++n)
            for (const std::size_t count : {std::size_t{1}, std::size_t{7}, std::size_t{64}, std::size_t{131073}})
                CHECK(verify(a, n, count, Fault::none).ok);

    CHECK(!verify(Algo::ring, 8, 1001, Fault::remainder).ok);
    CHECK(verify(Algo::ring, 8, 1000, Fault::remainder).ok);
    CHECK(!verify(Algo::doubling, 6, 100, Fault::unfold).ok);
    CHECK(verify(Algo::doubling, 8, 100, Fault::unfold).ok);
    CHECK(verify(Algo::doubling, 6, 100, Fault::unfold).wrong_ranks == (std::vector<int>{1, 3}));

    const Repro r = smallest_failure(Algo::ring, Fault::remainder);
    CHECK(r.found && r.ranks == 2 && r.count == 1);
    CHECK(!smallest_failure(Algo::tree, Fault::remainder).found);

    Config c;
    CHECK(diagnose(simulate(c).trace, c.ranks).empty());
    for (const Algo a : kAlgos) {
        c = {};
        c.algo = a;
        c.fault = Fault::slow_link;
        c.bad_rank = 5;
        const auto found = diagnose(simulate(c).trace, c.ranks);
        CHECK(found.size() == 1 && found[0].starts_with("Rank 5 "));
        c.fault = Fault::late_rank;
        const auto late = diagnose(simulate(c).trace, c.ranks);
        CHECK(late.size() == 1 && late[0].starts_with("Rank 5 posted"));
    }

    c = {};
    c.bytes = 8;
    CHECK(simulate(c).rendezvous == 0);
    c.bytes = kMaxBytes;
    const Timing big = simulate(c);
    CHECK(big.rendezvous == big.messages);
    c.algo = Algo::doubling;
    CHECK(simulate(c).total_us > big.total_us);

    CHECK(handle("GET", "/health", "").status == 200);
    CHECK(handle("POST", "/api/run", "").status == 405);
    const Response e = handle("GET", "/api/run?ranks=65", "");
    CHECK(e.status == 400 && e.body.find("\"field\":\"ranks\"") != std::string::npos);
    for (const char* q : {"bytes=12", "algo=x", "fault=x", "eager=-1", "bad_rank=8", "nope=1", "ranks="})
        CHECK(handle("GET", std::string("/api/run?") + q, "").status == 400);
    CHECK(handle("GET", "/api/run?ranks=64&bytes=67108864&fault=remainder", "").status == 200);
    const Response s = handle("GET", "/api/sweep?ranks=6&fault=unfold", "");
    CHECK(s.body.find("\"recursive-doubling\":null") != std::string::npos);

    std::printf(failures ? "%d checks failed\n" : "all checks passed\n", failures);
    return failures ? 1 : 0;
}
