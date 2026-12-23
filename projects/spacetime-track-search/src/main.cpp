#include <charconv>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <optional>
#include <string>

#include "httplib.h"
#include "engine.hpp"
#include "world.hpp"

using namespace sts;

namespace {

constexpr std::size_t kMapPoints = 5000;
constexpr std::size_t kMeetingLimit = 600'000;

struct BadRequest {
    std::string what;
};

long long number(const httplib::Request& req, const char* name, long long lo, long long hi,
                 std::optional<long long> fallback = {}) {
    if (!req.has_param(name)) {
        if (fallback) return *fallback;
        throw BadRequest{std::string("missing ") + name};
    }
    const std::string text = req.get_param_value(name);
    long long v = 0;
    const auto [end, err] = std::from_chars(text.data(), text.data() + text.size(), v);
    if (err != std::errc{} || end != text.data() + text.size() || v < lo || v > hi)
        throw BadRequest{std::string(name) + " must be a whole number from " + std::to_string(lo) + " to " + std::to_string(hi)};
    return v;
}

Box box_of(const httplib::Request& req) {
    const long long last = kDays * kTicksPerDay;
    const Box q{std::int32_t(number(req, "x0", 0, kWidth)), std::int32_t(number(req, "x1", 0, kWidth)),
                std::int32_t(number(req, "y0", 0, kHeight)), std::int32_t(number(req, "y1", 0, kHeight)),
                std::uint32_t(number(req, "t0", 0, last)), std::uint32_t(number(req, "t1", 0, last))};
    if (q.x0 > q.x1 || q.y0 > q.y1 || q.t0 > q.t1) throw BadRequest{"the box is inside out"};
    return q;
}

// A newer search from the same browser tab stops the one still running for it.
class Latest {
public:
    std::stop_token begin(const std::string& tab) {
        const std::scoped_lock lock(mutex_);
        if (running_.size() > 512) running_.clear();
        auto& source = running_[tab];
        source.request_stop();
        source = std::stop_source{};
        return source.get_token();
    }

private:
    std::mutex mutex_;
    std::map<std::string, std::stop_source> running_;
};

std::string fixed(double v, int places) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.*f", places, v);
    return buf;
}

double ms_since(std::chrono::steady_clock::time_point start) {
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
}

template <class T, class F>
std::string array_of(const T& items, const F& one) {
    std::string s = "[";
    for (const auto& item : items) {
        if (s.size() > 1) s += ',';
        s += one(item);
    }
    return s + "]";
}

std::string point(const Obs& o) {
    return "[" + std::to_string(o.x) + "," + std::to_string(o.y) + "," + std::to_string(o.t) + "," + std::to_string(o.id) + "]";
}

}  // namespace

int main(int argc, char** argv) {
    const char* env = std::getenv("PORT");
    const int port = env ? std::atoi(env) : 8080;
    if (argc > 1 && std::string(argv[1]) == "--health") {
        httplib::Client client("127.0.0.1", port);
        const auto res = client.Get("/health");
        return res && res->status == 200 ? 0 : 1;
    }

    const auto rows = std::make_shared<const std::vector<Obs>>(make_world());
    const auto indexes = build_all(rows);
    Latest latest;
    std::mutex timing, linking;  // linking: one meeting search at a time bounds peak memory

    httplib::Server server;
    server.set_mount_point("/", "web");

    auto api = [&server](const char* path, auto handler) {
        server.Get(path, [handler](const httplib::Request& req, httplib::Response& res) {
            try {
                res.set_content(handler(req), "application/json");
            } catch (const BadRequest& bad) {
                res.status = 400;
                res.set_content("{\"error\":\"" + bad.what + "\"}", "application/json");
            }
        });
    };

    api("/health", [&](const httplib::Request&) {
        return "{\"status\":\"ok\",\"records\":" + std::to_string(rows->size()) + "}";
    });

    api("/api/info", [&](const httplib::Request&) {
        return "{\"records\":" + std::to_string(rows->size()) + ",\"layouts\":" +
               array_of(indexes, [&](const auto& i) {
                   return "{\"key\":\"" + i->key() + "\",\"label\":\"" + i->label() + "\",\"bytesPerRecord\":" +
                          fixed(double(i->bytes()) / rows->size(), 1) + ",\"buildMs\":" + fixed(i->build_ms, 0) + "}";
               }) + "}";
    });

    api("/api/search", [&](const httplib::Request& req) {
        const Box q = box_of(req);
        const std::string layout = req.has_param("layout") ? req.get_param_value("layout") : "packed";
        const Index* index = nullptr;
        for (const auto& i : indexes)
            if (i->key() == layout) index = i.get();
        if (!index) throw BadRequest{"unknown layout"};
        const auto threads = unsigned(number(req, "threads", 1, 8, 1));
        const auto metres = std::int32_t(number(req, "metres", 20, 1000, 100));
        const auto windows = std::uint32_t(number(req, "windows", 1, 50, 3));
        const std::stop_token stop =
            req.has_param("tab") ? latest.begin(req.get_param_value("tab").substr(0, 40)) : std::stop_token{};

        std::vector<Obs> hits;
        auto start = std::chrono::steady_clock::now();
        const Stats stats = index->query(q, &hits, stop, threads);
        const double search_ms = ms_since(start);
        if (stats.cancelled) return std::string("{\"cancelled\":true}");

        std::vector<Obs> shown;
        const std::size_t step = hits.size() / kMapPoints + 1;
        for (std::size_t i = 0; i < hits.size(); i += step) shown.push_back(hits[i]);

        std::string meetings = "null";
        double meet_ms = 0;
        if (hits.size() <= kMeetingLimit) {
            const std::scoped_lock lock(linking);
            start = std::chrono::steady_clock::now();
            auto found = find_meetings(hits, metres, windows);
            meet_ms = ms_since(start);
            const std::size_t total = found.size();
            if (found.size() > 25) found.resize(25);
            meetings = "{\"total\":" + std::to_string(total) + ",\"rows\":" + array_of(found, [](const Meeting& m) {
                           return "{\"a\":" + std::to_string(m.a) + ",\"b\":" + std::to_string(m.b) +
                                  ",\"windows\":" + std::to_string(m.windows) + ",\"first\":" + std::to_string(m.first) +
                                  ",\"last\":" + std::to_string(m.last) + ",\"x\":" + std::to_string(m.x) +
                                  ",\"y\":" + std::to_string(m.y) + "}";
                       }) + "}";
        }
        std::set<std::uint32_t> vessels;
        for (const Obs& o : hits) vessels.insert(o.id);
        return "{\"count\":" + std::to_string(stats.count) + ",\"vessels\":" + std::to_string(vessels.size()) +
               ",\"examined\":" + (index->counts_examined() ? std::to_string(stats.examined) : "null") +
               ",\"searchMs\":" + fixed(search_ms, 2) + ",\"meetMs\":" + fixed(meet_ms, 1) +
               ",\"points\":" + array_of(shown, point) + ",\"meetings\":" + meetings + "}";
    });

    api("/api/compare", [&](const httplib::Request& req) {
        const Box q = box_of(req);
        const auto threads = unsigned(number(req, "threads", 1, 8, 1));
        const std::scoped_lock one_at_a_time(timing);
        const std::uint64_t truth = indexes.front()->query(q).checksum;
        return "{\"rows\":" + array_of(indexes, [&](const auto& i) {
                   std::array<double, 5> ms{};
                   Stats s;
                   for (double& m : ms) {
                       const auto start = std::chrono::steady_clock::now();
                       s = i->query(q, nullptr, {}, threads);
                       m = ms_since(start);
                   }
                   std::ranges::sort(ms);
                   return "{\"label\":\"" + i->label() + "\",\"ms\":" + fixed(ms[2], 3) + ",\"examined\":" +
                          (i->counts_examined() ? std::to_string(s.examined) : "null") + ",\"count\":" +
                          std::to_string(s.count) + ",\"same\":" + (s.checksum == truth ? "true" : "false") +
                          ",\"bytesPerRecord\":" + fixed(double(i->bytes()) / rows->size(), 1) + "}";
               }) + "}";
    });

    api("/api/track", [&](const httplib::Request& req) {
        const auto a = std::uint32_t(number(req, "a", 0, 399));
        const auto b = std::uint32_t(number(req, "b", 0, 399));
        const auto from = std::uint32_t(number(req, "t0", 0, kDays * kTicksPerDay));
        const auto to = std::uint32_t(number(req, "t1", 0, kDays * kTicksPerDay));
        std::vector<Obs> pa, pb;
        for (const Obs& o : *rows) {
            if (o.t < from || o.t > to) continue;
            if (o.id == a) pa.push_back(o);
            if (o.id == b) pb.push_back(o);
        }
        return "{\"a\":" + array_of(pa, point) + ",\"b\":" + array_of(pb, point) + "}";
    });

    std::printf("listening on %d with %zu records\n", port, rows->size());
    std::fflush(stdout);
    return server.listen("0.0.0.0", port) ? 0 : 1;
}
