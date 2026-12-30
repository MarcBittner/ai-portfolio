#pragma once
#include <nlohmann/json.hpp>
#include <set>
#include <string>
#include <string_view>
#include <vector>

namespace gate {

using Json = nlohmann::ordered_json;

struct Layer {
    std::string id, kind, name, text, color;
    int x, y, w, h, size;
    bool locked, visible;
};

struct Document {
    int width = 600, height = 800;
    std::string background = "#14213d";
    std::vector<Layer> layers;
    Layer* find(std::string_view id);
};

Document sample_document();
Json to_json(const Document&);
double contrast(std::string_view a, std::string_view b);

struct Policy {
    std::set<std::string> grants{"edit"};
    bool approved = false;
};

struct Step {
    std::string tool, layer, stage, detail;
    bool ok = false;
};

struct Outcome {
    // committed | refused | needs_approval
    std::string status;
    std::vector<Step> steps;
    std::vector<std::string> notes;
    Document document;
    std::vector<std::string> exports;
};

inline constexpr std::size_t kMaxReply = 8192;
inline constexpr std::size_t kMaxActions = 12;
inline constexpr int kMaxDepth = 8;

bool parse_strict(std::string_view text, Json& out, std::string& error);
Outcome run(std::string_view reply, const Document& start, const Policy& policy);
Json to_json(const Outcome&);

}
