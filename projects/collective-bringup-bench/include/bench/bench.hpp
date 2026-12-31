#pragma once
#include <array>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace bench {

enum class Algo { ring, doubling, rabenseifner, tree };
enum class Fault { none, remainder, unfold, slow_link, late_rank };

inline constexpr std::array<Algo, 4> kAlgos{Algo::ring, Algo::doubling, Algo::rabenseifner, Algo::tree};
inline constexpr int kMinRanks = 2, kMaxRanks = 64;
inline constexpr std::uint64_t kMinBytes = 8, kMaxBytes = 64ULL << 20;
inline constexpr std::size_t kElem = 8;

struct Config {
    Algo algo = Algo::ring;
    Fault fault = Fault::none;
    int ranks = 8;
    std::uint64_t bytes = 1 << 20;
    std::uint64_t eager = 16384;
    int bad_rank = 3;
};

// elements [first, first + count) go from src to dst; reduce adds them, otherwise they overwrite
struct Msg {
    int src, dst;
    std::size_t first, count;
    bool reduce;
};
using Schedule = std::vector<std::vector<Msg>>;

Schedule schedule(Algo, int ranks, std::size_t count, Fault);

struct Check {
    bool ok = true;
    std::size_t elements = 0;
    std::vector<int> wrong_ranks;
    std::size_t first_wrong = 0;
    std::int64_t expected = 0, got = 0;
};

// runs the schedule on real integers
Check verify(Algo, int ranks, std::size_t count, Fault);

struct Span {
    int rank;
    double start, end;
    char kind; // w wait, x transfer, c copy or reduce
};

struct Record {
    int src, dst;
    std::uint64_t bytes;
    double posted_src, posted_dst, wire_us;
};

struct Timing {
    double total_us = 0;
    int rounds = 0;
    std::uint64_t messages = 0, rendezvous = 0, wire_bytes = 0;
    std::vector<double> wait_us;
    std::vector<Span> spans;
    std::vector<Record> trace;
};

Timing simulate(const Config&);

// reads only the trace, never the injected fault
std::vector<std::string> diagnose(const std::vector<Record>&, int ranks);

struct Repro {
    bool found = false;
    int ranks = 0;
    std::size_t count = 0;
};

Repro smallest_failure(Algo, Fault);

const char* name(Algo);
const char* name(Fault);

struct Response {
    int status;
    std::string type, body;
};

Response handle(std::string_view method, std::string_view target, std::string_view page);
int serve(int port, const std::string& page);

}
