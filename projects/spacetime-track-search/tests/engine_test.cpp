#include <cstdio>
#include <cstdlib>

#include "../src/engine.hpp"
#include "../src/world.hpp"

#define CHECK(c) \
    do { \
        if (!(c)) { \
            std::fprintf(stderr, "FAIL %s:%d %s\n", __FILE__, __LINE__, #c); \
            std::exit(1); \
        } \
    } while (0)

using namespace sts;

static void layouts_agree(const std::shared_ptr<const std::vector<Obs>>& rows, const Box& span, int queries) {
    const auto all = build_all(rows);
    Rng rng{11};
    for (int n = 0; n < queries; ++n) {
        auto pick = [&](std::int64_t lo, std::int64_t hi) {
            std::int64_t a = lo + std::int64_t(rng.next() % std::uint64_t(hi - lo + 1));
            std::int64_t b = lo + std::int64_t(rng.next() % std::uint64_t(hi - lo + 1));
            return std::pair{std::min(a, b), std::max(a, b)};
        };
        const auto [x0, x1] = pick(span.x0, span.x1);
        const auto [y0, y1] = pick(span.y0, span.y1);
        const auto [t0, t1] = pick(span.t0, span.t1);
        const Box q = n == 0 ? span : Box{std::int32_t(x0), std::int32_t(x1), std::int32_t(y0), std::int32_t(y1),
                                          std::uint32_t(t0), std::uint32_t(t1)};
        const Stats truth = all[0]->query(q);
        for (const auto& index : all)
            for (unsigned threads : {1u, 4u}) {
                std::vector<Obs> out;
                const Stats got = index->query(q, &out, {}, threads);
                CHECK(got.count == truth.count);
                CHECK(got.checksum == truth.checksum);
                CHECK(out.size() == truth.count);
            }
    }
}

int main() {
    const auto rows = std::make_shared<const std::vector<Obs>>(make_world(400));
    CHECK(rows->size() == 1'008'000);
    const Box everything{0, kWidth, 0, kHeight, 0, kDays * kTicksPerDay};
    layouts_agree(rows, everything, 60);

    // Wider than a 16-bit offset in every dimension: the packed layout must still be exact.
    Rng rng{3};
    std::vector<Obs> wide;
    for (std::uint32_t i = 0; i < 5000; ++i)
        wide.push_back({rng.below(5'000'000), rng.below(5'000'000), std::uint32_t(rng.below(2'000'000)), i % 900});
    layouts_agree(std::make_shared<const std::vector<Obs>>(wide), {0, 5'000'000, 0, 5'000'000, 0, 2'000'000}, 40);

    const auto all = build_all(rows);
    const Box night{15'000, 32'000, 32'000, 48'000, tick(3, 0), tick(3, 6)};
    CHECK(all[2]->query(night).examined < rows->size() / 10);
    CHECK(all[3]->bytes() < all[2]->bytes() * 6 / 10);

    std::stop_source stop;
    stop.request_stop();
    for (const auto& index : all)
        for (unsigned threads : {1u, 4u}) CHECK(index->query(everything, nullptr, stop.get_token(), threads).cancelled);

    std::vector<Obs> hits;
    all[3]->query({0, kWidth, 0, kHeight, tick(3, 0), tick(6, 6)}, &hits);
    const auto meetings = find_meetings(hits, 100, 3);
    for (const auto& planted : kPlanted) {
        bool found = false;
        for (const auto& m : meetings) found |= m.a == std::min(planted.a, planted.b) && m.b == std::max(planted.a, planted.b);
        CHECK(found);
    }
    std::printf("ok: %zu records, %zu meetings, 5 layouts agree on 100 queries\n", rows->size(), meetings.size());
    for (const auto& index : all) {
        const Stats s = index->query(night);
        std::printf("  %-28s %5.1f B/record  examined %llu  hits %llu\n", index->label().c_str(),
                    double(index->bytes()) / rows->size(), (unsigned long long)s.examined, (unsigned long long)s.count);
    }
}
