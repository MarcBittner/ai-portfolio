#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <memory>
#include <span>
#include <stop_token>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include <boost/geometry.hpp>
#include <boost/geometry/index/rtree.hpp>

namespace sts {

inline constexpr std::uint32_t kTicksPerDay = 8640;  // one tick is 10 seconds

struct Obs {
    std::int32_t x, y;  // metres east and north of the south-west corner
    std::uint32_t t;
    std::uint32_t id;
};
static_assert(sizeof(Obs) == 16);

struct Box {
    std::int32_t x0, x1, y0, y1;
    std::uint32_t t0, t1;

    bool has(std::int32_t x, std::int32_t y, std::uint32_t t) const {
        return x >= x0 && x <= x1 && y >= y0 && y <= y1 && t >= t0 && t <= t1;
    }
};

struct Stats {
    std::uint64_t count = 0;
    std::uint64_t checksum = 0;  // order independent, so layouts can be compared
    std::uint64_t examined = 0;
    bool cancelled = false;

    Stats& operator+=(const Stats& o) {
        count += o.count;
        checksum += o.checksum;
        examined += o.examined;
        cancelled |= o.cancelled;
        return *this;
    }
};

inline std::uint64_t fingerprint(const Obs& o) {
    std::uint64_t h = (std::uint64_t(std::uint32_t(o.x)) << 32 | std::uint32_t(o.y)) * 0x9e3779b97f4a7c15ULL;
    h ^= (std::uint64_t(o.t) << 32 | o.id) * 0xc2b2ae3d27d4eb4fULL;
    return h ^ (h >> 29);
}

struct Sink {
    Stats stats;
    std::vector<Obs>* out;

    void take(const Obs& o) {
        ++stats.count;
        stats.checksum += fingerprint(o);
        if (out) out->push_back(o);
    }
};

class Index {
public:
    virtual ~Index() = default;
    virtual std::string key() const = 0;
    virtual std::string label() const = 0;
    virtual std::size_t bytes() const = 0;
    virtual bool counts_examined() const { return true; }
    virtual Stats query(const Box& q, std::vector<Obs>* out = nullptr, std::stop_token stop = {},
                        unsigned threads = 1) const = 0;

    double build_ms = 0;
};

inline constexpr std::size_t kStopCheck = 4096;

inline Stats scan_range(std::span<const Obs> rows, const Box& q, std::vector<Obs>* out, const std::stop_token& stop) {
    Sink sink{{}, out};
    for (std::size_t i = 0; i < rows.size(); i += kStopCheck) {
        if (stop.stop_requested()) {
            sink.stats.cancelled = true;
            break;
        }
        const auto chunk = rows.subspan(i, std::min(kStopCheck, rows.size() - i));
        for (const Obs& o : chunk)
            if (q.has(o.x, o.y, o.t)) sink.take(o);
        sink.stats.examined += chunk.size();
    }
    return sink.stats;
}

class FullScan final : public Index {
public:
    explicit FullScan(std::shared_ptr<const std::vector<Obs>> rows) : rows_(std::move(rows)) {}
    std::string key() const override { return "scan"; }
    std::string label() const override { return "Read every record"; }
    std::size_t bytes() const override { return rows_->size() * sizeof(Obs); }
    Stats query(const Box& q, std::vector<Obs>* out, std::stop_token stop, unsigned) const override {
        return scan_range(*rows_, q, out, stop);
    }

private:
    std::shared_ptr<const std::vector<Obs>> rows_;
};

class TimeSorted final : public Index {
public:
    explicit TimeSorted(const std::vector<Obs>& rows) : rows_(rows) {
        std::ranges::stable_sort(rows_, {}, &Obs::t);
    }
    std::string key() const override { return "time"; }
    std::string label() const override { return "Sorted by time"; }
    std::size_t bytes() const override { return rows_.size() * sizeof(Obs); }
    Stats query(const Box& q, std::vector<Obs>* out, std::stop_token stop, unsigned) const override {
        const auto lo = std::ranges::lower_bound(rows_, q.t0, {}, &Obs::t);
        const auto hi = std::ranges::upper_bound(rows_, q.t1, {}, &Obs::t);
        if (hi <= lo) return {};
        return scan_range({std::to_address(lo), std::size_t(hi - lo)}, q, out, stop);
    }

private:
    std::vector<Obs> rows_;
};

struct Zone {
    Box box;
    std::uint32_t begin, end;
};

inline std::uint64_t spread3(std::uint64_t v) {
    std::uint64_t r = 0;
    for (int b = 0; b < 10; ++b) r |= (v >> b & 1) << (3 * b);
    return r;
}

// Orders records along a 3-D Z-order curve and cuts it into blocks. A block is also cut early when its
// spread in any dimension would not fit a 16-bit offset, which keeps the packed layout exact.
inline void build_blocks(const std::vector<Obs>& in, std::size_t block_size, std::vector<Obs>& rows,
                         std::vector<Zone>& zones) {
    rows.clear();
    zones.clear();
    if (in.empty()) return;
    Box all{in[0].x, in[0].x, in[0].y, in[0].y, in[0].t, in[0].t};
    auto grow = [](Box& b, const Obs& o) {
        b = {std::min(b.x0, o.x), std::max(b.x1, o.x), std::min(b.y0, o.y),
             std::max(b.y1, o.y), std::min(b.t0, o.t), std::max(b.t1, o.t)};
    };
    for (const Obs& o : in) grow(all, o);
    auto q10 = [](std::int64_t v, std::int64_t lo, std::int64_t hi) {
        return std::uint64_t((v - lo) * 1023 / std::max<std::int64_t>(1, hi - lo));
    };
    std::vector<std::pair<std::uint32_t, std::uint32_t>> order(in.size());
    for (std::uint32_t i = 0; i < in.size(); ++i) {
        const Obs& o = in[i];
        const auto key = spread3(q10(o.x, all.x0, all.x1)) | spread3(q10(o.y, all.y0, all.y1)) << 1 |
                         spread3(q10(o.t, all.t0, all.t1)) << 2;
        order[i] = {std::uint32_t(key), i};
    }
    std::ranges::sort(order);
    rows.reserve(in.size());
    for (const auto& [key, i] : order) {
        const Obs& o = in[i];
        bool fresh = zones.empty() || zones.back().end - zones.back().begin >= block_size;
        if (!fresh) {
            Box b = zones.back().box;
            grow(b, o);
            fresh = std::int64_t(b.x1) - b.x0 > 0xffff || std::int64_t(b.y1) - b.y0 > 0xffff || b.t1 - b.t0 > 0xffff;
        }
        const auto at = std::uint32_t(rows.size());
        if (fresh) zones.push_back({{o.x, o.x, o.y, o.y, o.t, o.t}, at, at});
        grow(zones.back().box, o);
        ++zones.back().end;
        rows.push_back(o);
    }
}

inline bool disjoint(const Box& a, const Box& b) {
    return a.x1 < b.x0 || a.x0 > b.x1 || a.y1 < b.y0 || a.y0 > b.y1 || a.t1 < b.t0 || a.t0 > b.t1;
}

inline bool inside(const Box& a, const Box& q) {
    return a.x0 >= q.x0 && a.x1 <= q.x1 && a.y0 >= q.y0 && a.y1 <= q.y1 && a.t0 >= q.t0 && a.t1 <= q.t1;
}

// Splits the block list across threads; each thread has its own result, so nothing is shared while reading.
template <class Visit>
Stats over_zones(const std::vector<Zone>& zones, const Box& q, std::vector<Obs>* out, const std::stop_token& stop,
                 unsigned threads, const Visit& visit) {
    auto run = [&](std::size_t from, std::size_t to, Sink& sink) {
        for (std::size_t i = from; i < to; ++i) {
            if (i % 64 == 0 && stop.stop_requested()) {
                sink.stats.cancelled = true;
                return;
            }
            if (!disjoint(zones[i].box, q)) visit(zones[i], inside(zones[i].box, q), sink);
        }
    };
    threads = std::clamp<unsigned>(threads, 1, 16);
    if (threads == 1 || zones.size() < threads) {
        Sink sink{{}, out};
        run(0, zones.size(), sink);
        return sink.stats;
    }
    std::vector<std::vector<Obs>> parts(threads);
    std::vector<Sink> sinks;
    for (unsigned w = 0; w < threads; ++w) sinks.push_back({{}, out ? &parts[w] : nullptr});
    {
        std::vector<std::jthread> pool;
        for (unsigned w = 0; w < threads; ++w)
            pool.emplace_back([&, w] { run(zones.size() * w / threads, zones.size() * (w + 1) / threads, sinks[w]); });
    }
    Stats total;
    for (unsigned w = 0; w < threads; ++w) {
        total += sinks[w].stats;
        if (out) out->insert(out->end(), parts[w].begin(), parts[w].end());
    }
    return total;
}

class Blocks final : public Index {
public:
    explicit Blocks(const std::vector<Obs>& in, std::size_t block_size = 256) { build_blocks(in, block_size, rows_, zones_); }
    std::string key() const override { return "blocks"; }
    std::string label() const override { return "Space-time blocks"; }
    std::size_t bytes() const override { return rows_.size() * sizeof(Obs) + zones_.size() * sizeof(Zone); }
    Stats query(const Box& q, std::vector<Obs>* out, std::stop_token stop, unsigned threads) const override {
        return over_zones(zones_, q, out, stop, threads, [&](const Zone& z, bool whole, Sink& s) {
            for (std::uint32_t i = z.begin; i < z.end; ++i)
                if (whole || q.has(rows_[i].x, rows_[i].y, rows_[i].t)) s.take(rows_[i]);
            s.stats.examined += z.end - z.begin;
        });
    }

private:
    std::vector<Obs> rows_;
    std::vector<Zone> zones_;
};

struct Packed {
    std::uint16_t dx, dy, dt, id;
};
static_assert(sizeof(Packed) == 8);

class PackedBlocks final : public Index {
public:
    explicit PackedBlocks(const std::vector<Obs>& in, std::size_t block_size = 256) {
        std::vector<Obs> sorted;
        build_blocks(in, block_size, sorted, zones_);
        rows_.reserve(sorted.size());
        for (const Zone& z : zones_)
            for (std::uint32_t i = z.begin; i < z.end; ++i) {
                const Obs& o = sorted[i];
                rows_.push_back({std::uint16_t(o.x - z.box.x0), std::uint16_t(o.y - z.box.y0),
                                 std::uint16_t(o.t - z.box.t0), std::uint16_t(o.id)});
            }
    }
    std::string key() const override { return "packed"; }
    std::string label() const override { return "Space-time blocks, packed"; }
    std::size_t bytes() const override { return rows_.size() * sizeof(Packed) + zones_.size() * sizeof(Zone); }
    Stats query(const Box& q, std::vector<Obs>* out, std::stop_token stop, unsigned threads) const override {
        return over_zones(zones_, q, out, stop, threads, [&](const Zone& z, bool whole, Sink& s) {
            for (std::uint32_t i = z.begin; i < z.end; ++i) {
                const Packed p = rows_[i];
                const Obs o{z.box.x0 + p.dx, z.box.y0 + p.dy, z.box.t0 + p.dt, p.id};
                if (whole || q.has(o.x, o.y, o.t)) s.take(o);
            }
            s.stats.examined += z.end - z.begin;
        });
    }

private:
    std::vector<Packed> rows_;
    std::vector<Zone> zones_;
};

template <class T>
struct Counting {
    using value_type = T;
    std::size_t* used;

    explicit Counting(std::size_t* u) : used(u) {}
    template <class U>
    Counting(const Counting<U>& o) : used(o.used) {}
    T* allocate(std::size_t n) {
        *used += n * sizeof(T);
        return std::allocator<T>{}.allocate(n);
    }
    void deallocate(T* p, std::size_t n) {
        *used -= n * sizeof(T);
        std::allocator<T>{}.deallocate(p, n);
    }
    template <class U>
    bool operator==(const Counting<U>& o) const { return used == o.used; }
};

class BoostRTree final : public Index {
    using Point = boost::geometry::model::point<std::int32_t, 3, boost::geometry::cs::cartesian>;
    using Value = std::pair<Point, std::uint32_t>;
    using Tree = boost::geometry::index::rtree<Value, boost::geometry::index::rstar<16>,
                                               boost::geometry::index::indexable<Value>,
                                               boost::geometry::index::equal_to<Value>, Counting<Value>>;

public:
    explicit BoostRTree(std::shared_ptr<const std::vector<Obs>> rows) : rows_(std::move(rows)) {
        std::vector<Value> values;
        values.reserve(rows_->size());
        for (std::uint32_t i = 0; i < rows_->size(); ++i) {
            const Obs& o = (*rows_)[i];
            values.emplace_back(Point(o.x, o.y, std::int32_t(o.t)), i);
        }
        tree_ = std::make_unique<Tree>(values.begin(), values.end(), boost::geometry::index::rstar<16>{},
                                       boost::geometry::index::indexable<Value>{},
                                       boost::geometry::index::equal_to<Value>{}, Counting<Value>{&used_});
    }
    std::string key() const override { return "rtree"; }
    std::string label() const override { return "Boost R-tree (library)"; }
    std::size_t bytes() const override { return used_ + rows_->size() * sizeof(Obs); }
    bool counts_examined() const override { return false; }
    Stats query(const Box& q, std::vector<Obs>* out, std::stop_token stop, unsigned) const override {
        namespace bgi = boost::geometry::index;
        const boost::geometry::model::box<Point> box(Point(q.x0, q.y0, std::int32_t(q.t0)),
                                                     Point(q.x1, q.y1, std::int32_t(q.t1)));
        Sink sink{{}, out};
        std::size_t n = 0;
        for (auto it = tree_->qbegin(bgi::intersects(box)); it != tree_->qend(); ++it) {
            if (n++ % kStopCheck == 0 && stop.stop_requested()) {
                sink.stats.cancelled = true;
                break;
            }
            sink.take((*rows_)[it->second]);
        }
        return sink.stats;
    }

private:
    std::shared_ptr<const std::vector<Obs>> rows_;
    std::size_t used_ = 0;
    std::unique_ptr<Tree> tree_;
};

template <class T, class... A>
std::unique_ptr<Index> timed(A&&... args) {
    const auto start = std::chrono::steady_clock::now();
    auto index = std::make_unique<T>(std::forward<A>(args)...);
    index->build_ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    return index;
}

inline std::vector<std::unique_ptr<Index>> build_all(const std::shared_ptr<const std::vector<Obs>>& rows) {
    std::vector<std::unique_ptr<Index>> all;
    all.push_back(timed<FullScan>(rows));
    all.push_back(timed<TimeSorted>(*rows));
    all.push_back(timed<Blocks>(*rows));
    all.push_back(timed<PackedBlocks>(*rows));
    all.push_back(timed<BoostRTree>(rows));
    return all;
}

}  // namespace sts
