#include "bench/bench.hpp"

#include <nlohmann/json.hpp>

#include <charconv>
#include <map>
#include <optional>

namespace bench {
namespace {

using Json = nlohmann::ordered_json;

Response json(int status, const Json& body) {
    return {status, "application/json", body.dump(-1, ' ', false, Json::error_handler_t::replace)};
}

Response bad(std::string_view field, std::string_view why) {
    return json(400, {{"error", {{"field", field}, {"message", why}}}});
}

struct Invalid {
    std::string field, message;
};

std::uint64_t number(const std::string& field, const std::string& text, std::uint64_t lo, std::uint64_t hi) {
    std::uint64_t v = 0;
    const auto [end, ec] = std::from_chars(text.data(), text.data() + text.size(), v);
    if (ec != std::errc{} || end != text.data() + text.size() || v < lo || v > hi)
        throw Invalid{field, "a whole number from " + std::to_string(lo) + " to " + std::to_string(hi)};
    return v;
}

Config parse(std::string_view query) {
    Config c;
    std::map<std::string, std::string> q;
    while (!query.empty()) {
        const auto amp = query.find('&');
        const auto pair = query.substr(0, amp);
        const auto eq = pair.find('=');
        if (!pair.empty())
            q[std::string(pair.substr(0, eq))] = eq == std::string_view::npos ? "" : std::string(pair.substr(eq + 1));
        query = amp == std::string_view::npos ? std::string_view{} : query.substr(amp + 1);
    }
    for (const auto& [k, v] : q) {
        if (k == "ranks") c.ranks = static_cast<int>(number(k, v, kMinRanks, kMaxRanks));
        else if (k == "bytes") c.bytes = number(k, v, kMinBytes, kMaxBytes);
        else if (k == "eager") c.eager = number(k, v, 0, kMaxBytes);
        else if (k == "bad_rank") c.bad_rank = static_cast<int>(number(k, v, 0, kMaxRanks - 1));
        else if (k == "algo") {
            bool hit = false;
            for (const Algo a : kAlgos)
                if (v == name(a)) c.algo = a, hit = true;
            if (!hit) throw Invalid{k, "ring, recursive-doubling, rabenseifner or binomial-tree"};
        } else if (k == "fault") {
            bool hit = false;
            for (int i = 0; i <= static_cast<int>(Fault::late_rank); ++i)
                if (v == name(static_cast<Fault>(i))) c.fault = static_cast<Fault>(i), hit = true;
            if (!hit) throw Invalid{k, "none, remainder, unfold, slow-link or late-rank"};
        } else
            throw Invalid{k, "unknown parameter"};
    }
    if (c.bytes % kElem) throw Invalid{"bytes", "must be a multiple of 8, one 64-bit element"};
    if (c.bad_rank >= c.ranks) {
        if (q.contains("bad_rank")) throw Invalid{"bad_rank", "must be below ranks"};
        c.bad_rank = c.ranks - 1;
    }
    return c;
}

Json check_json(const Check& c) {
    return {{"ok", c.ok},           {"elements", c.elements},       {"wrong_ranks", c.wrong_ranks},
            {"first_wrong", c.first_wrong}, {"expected", c.expected}, {"got", c.got}};
}

Json run(const Config& cfg) {
    const Check check = verify(cfg.algo, cfg.ranks, cfg.bytes / kElem, cfg.fault);
    const Timing t = simulate(cfg);
    Json spans = Json::array();
    for (const Span& s : t.spans)
        if (s.rank < 16) spans.push_back(Json::array({s.rank, s.start, s.end, std::string(1, s.kind)}));
    Json repro = nullptr;
    if (!check.ok)
        if (const Repro r = smallest_failure(cfg.algo, cfg.fault); r.found)
            repro = {{"ranks", r.ranks}, {"elements", r.count}};
    return {{"algo", name(cfg.algo)},
            {"fault", name(cfg.fault)},
            {"ranks", cfg.ranks},
            {"bytes", cfg.bytes},
            {"eager", cfg.eager},
            {"check", check_json(check)},
            {"repro", repro},
            {"total_us", t.total_us},
            {"rounds", t.rounds},
            {"messages", t.messages},
            {"rendezvous", t.rendezvous},
            {"wire_bytes", t.wire_bytes},
            {"wait_us", t.wait_us},
            {"findings", diagnose(t.trace, cfg.ranks)},
            {"spans", spans}};
}

Json sweep(Config cfg) {
    Json rows = Json::array();
    for (std::uint64_t bytes = kMinBytes; bytes <= kMaxBytes; bytes *= 8) {
        cfg.bytes = bytes;
        Json times = Json::object();
        std::optional<Algo> best;
        double best_us = 0;
        for (const Algo a : kAlgos) {
            cfg.algo = a;
            // a schedule that returns wrong data is never recommended
            if (!verify(a, cfg.ranks, bytes / kElem, cfg.fault).ok) {
                times[name(a)] = nullptr;
                continue;
            }
            const double us = simulate(cfg).total_us;
            times[name(a)] = us;
            if (!best || us < best_us) best = a, best_us = us;
        }
        rows.push_back({{"bytes", bytes}, {"us", times}, {"best", best ? Json(name(*best)) : Json(nullptr)}});
    }
    return {{"ranks", cfg.ranks}, {"eager", cfg.eager}, {"rows", rows}};
}

}

Response handle(std::string_view method, std::string_view target, std::string_view page) {
    const auto mark = target.find('?');
    const auto path = target.substr(0, mark);
    const auto query = mark == std::string_view::npos ? std::string_view{} : target.substr(mark + 1);
    if (method != "GET" && method != "HEAD") return json(405, {{"error", {{"field", "method"}, {"message", "use GET"}}}});
    if (path == "/") return {200, "text/html; charset=utf-8", std::string(page)};
    if (path == "/health") return json(200, {{"ok", true}});
    if (path != "/api/run" && path != "/api/sweep")
        return json(404, {{"error", {{"field", "path"}, {"message", "not found"}}}});
    try {
        const Config cfg = parse(query);
        return json(200, path == "/api/run" ? run(cfg) : sweep(cfg));
    } catch (const Invalid& e) {
        return bad(e.field, e.message);
    }
}

}
