#include "gate/app.hpp"

#include <iostream>
#include <random>

using namespace gate;

static int failures = 0;
#define CHECK(x) \
    do { \
        if (!(x)) std::cerr << __FILE__ << ':' << __LINE__ << " failed: " #x "\n", ++failures; \
    } while (0)

static Outcome go(std::string_view reply, std::set<std::string> grants = {"edit"}, bool approved = false) {
    return run(reply, sample_document(), Policy{std::move(grants), approved});
}

int main() {
    const auto start = to_json(sample_document());

    auto ok = go(R"({"actions":[{"tool":"set_text","args":{"layer":"headline","text":"Winter Market"}}]})");
    CHECK(ok.status == "committed");
    CHECK(ok.document.find("headline")->text == "Winter Market");

    auto half = go(R"({"actions":[{"tool":"set_color","args":{"layer":"date","color":"#ffb703"}},)"
                   R"({"tool":"set_color","args":{"layer":"mark","color":"#ffb703"}}]})");
    CHECK(half.status == "refused");
    CHECK(half.steps.size() == 2 && half.steps.back().detail == "layer is locked");
    CHECK(to_json(half.document) == start);

    const char* del = R"({"actions":[{"tool":"delete_layer","args":{"layer":"note"}}]})";
    CHECK(go(del).status == "refused");
    auto waiting = go(del, {"delete"});
    CHECK(waiting.status == "needs_approval" && to_json(waiting.document) == start);
    CHECK(go(del, {"delete"}, true).document.find("note") == nullptr);
    CHECK(go(del, {"edit"}, true).status == "refused");

    CHECK(go(R"({"actions":[{"tool":"set_font_size","args":{"layer":"date","size":18446744073709551615}}]})").status == "refused");
    CHECK(go(R"({"actions":[{"tool":"set_text","tool":"export","args":{}}]})").steps.back().detail == "a key appears twice");
    CHECK(go(std::string(5000, '[')).steps.back().detail == "nested too deeply");
    CHECK(go(std::string(kMaxReply + 1, ' ')).status == "refused");
    CHECK(go("{\"actions\":[{\"tool\":\"set_text\",\"args\":{\"layer\":\"headline\",\"text\":\"\xff\"}}]}").status == "refused");

    const auto report = evaluate();
    CHECK(report["passed"] == report["total"]);

    CHECK(handle("GET", "/health", "", "").status == 200);
    CHECK(handle("POST", "/api/run", R"({"reply":7})", "").body.find("\"field\":\"reply\"") != std::string::npos);
    CHECK(handle("POST", "/api/run", R"({"reply":"{}","grants":["root"]})", "").status == 400);
    CHECK(handle("POST", "/api/run", "nonsense", "").status == 400);

    // Damaged replies never crash the gate and never change the document unless committed.
    std::mt19937 rng(7);
    for (int i = 0; i < 20000; ++i) {
        std::string s = cases()[rng() % cases().size()].reply;
        for (unsigned k = 0, n = 1 + rng() % 4; k < n; ++k) {
            const std::size_t at = rng() % (s.size() + 1);
            if (rng() % 2) s.insert(at, 1, static_cast<char>(rng() % 256));
            else if (at < s.size()) s.erase(at, 1 + rng() % 8);
        }
        const auto o = go(s, {"edit", "delete", "export"});
        CHECK(o.status == "committed" || to_json(o.document) == start);
        handle("POST", "/api/run", s, "");
        to_json(o).dump();
    }

    std::cout << (failures ? "FAILED " : "passed, failures ") << failures << '\n';
    return failures != 0;
}
