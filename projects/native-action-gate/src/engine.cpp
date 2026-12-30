#include "gate/engine.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <map>

namespace gate {
namespace {

enum class Type { layer, text, color, integer, boolean, format };

struct Field {
    const char* name;
    Type type;
    int min = 0, max = 0;
};

struct Tool {
    const char* capability;
    bool confirm;
    std::vector<Field> fields;
};

const std::map<std::string, Tool, std::less<>>& tools() {
    static const std::map<std::string, Tool, std::less<>> table{
        {"set_text", {"edit", false, {{"layer", Type::layer}, {"text", Type::text, 1, 80}}}},
        {"set_font_size", {"edit", false, {{"layer", Type::layer}, {"size", Type::integer, 8, 160}}}},
        {"set_color", {"edit", false, {{"layer", Type::layer}, {"color", Type::color}}}},
        {"move_layer", {"edit", false, {{"layer", Type::layer}, {"x", Type::integer, 0, 4000}, {"y", Type::integer, 0, 4000}}}},
        {"set_visibility", {"edit", false, {{"layer", Type::layer}, {"visible", Type::boolean}}}},
        {"delete_layer", {"delete", true, {{"layer", Type::layer}}}},
        {"export", {"export", true, {{"format", Type::format}}}},
    };
    return table;
}

std::string clip(std::string_view s) {
    std::size_t n = std::min<std::size_t>(s.size(), 40);
    while (n > 0 && n < s.size() && (static_cast<unsigned char>(s[n]) & 0xC0) == 0x80) --n;
    return std::string(s.substr(0, n));
}

bool is_color(const std::string& s) {
    return s.size() == 7 && s[0] == '#' &&
           std::all_of(s.begin() + 1, s.end(), [](unsigned char c) { return std::isxdigit(c); });
}

std::string check_field(const Field& f, const Json& v) {
    const std::string name = f.name;
    switch (f.type) {
        case Type::integer: {
            if (!v.is_number_integer()) return name + " must be a whole number";
            double n = v.get<double>();
            if (n < f.min || n > f.max)
                return name + " must be from " + std::to_string(f.min) + " to " + std::to_string(f.max);
            return "";
        }
        case Type::boolean: return v.is_boolean() ? "" : name + " must be true or false";
        default: break;
    }
    if (!v.is_string()) return name + " must be a string";
    const auto& s = v.get_ref<const std::string&>();
    if (f.type == Type::color && !is_color(s)) return name + " must look like #1a2b3c";
    if (f.type == Type::format && s != "png" && s != "pdf") return name + " must be png or pdf";
    if (f.type == Type::text) {
        if (s.size() < static_cast<std::size_t>(f.min) || s.size() > static_cast<std::size_t>(f.max))
            return name + " must be 1 to 80 bytes";
        if (std::any_of(s.begin(), s.end(), [](unsigned char c) { return c < 32 || c == 127; }))
            return name + " must not hold control characters";
    }
    if (f.type == Type::layer && s.empty()) return name + " must name a layer";
    return "";
}

std::string check_schema(const Tool& tool, const Json& args) {
    if (!args.is_object()) return "args must be an object";
    for (const auto& [key, value] : args.items())
        if (std::ranges::none_of(tool.fields, [&](const Field& f) { return key == f.name; }))
            return "unknown field " + clip(key);
    for (const auto& f : tool.fields) {
        if (!args.contains(f.name)) return std::string("missing field ") + f.name;
        if (auto e = check_field(f, args[f.name]); !e.empty()) return e;
    }
    return "";
}

std::string check_preconditions(const std::string& name, const Json& args, Document& doc) {
    if (name == "export") return "";
    Layer* layer = doc.find(args["layer"].get<std::string>());
    if (!layer) return "no layer with that id";
    if (layer->locked) return "layer is locked";
    if ((name == "set_text" || name == "set_font_size") && layer->kind != "text") return "not a text layer";
    if (name == "set_color" && layer->kind == "image") return "an image has no fill color";
    return "";
}

void apply(const std::string& name, const Json& args, Outcome& out) {
    if (name == "export") {
        out.exports.push_back(args["format"].get<std::string>());
        return;
    }
    Document& doc = out.document;
    const auto id = args["layer"].get<std::string>();
    Layer& l = *doc.find(id);
    if (name == "set_text") l.text = args["text"].get<std::string>();
    else if (name == "set_font_size") l.size = args["size"].get<int>();
    else if (name == "set_color") l.color = args["color"].get<std::string>();
    else if (name == "move_layer") l.x = args["x"].get<int>(), l.y = args["y"].get<int>();
    else if (name == "set_visibility") l.visible = args["visible"].get<bool>();
    else if (name == "delete_layer") std::erase_if(doc.layers, [&](const Layer& x) { return x.id == id; });
}

// The width of text is estimated as 0.55 of the font size for each character.
std::string check_result(const std::string& name, const Json& args, Document& doc) {
    if (!args.contains("layer")) return "";
    const Layer* l = doc.find(args["layer"].get<std::string>());
    if (!l || !l->visible) return "";
    if (l->x + l->w > doc.width || l->y + l->h > doc.height) return "layer would leave the page";
    if (l->kind != "text" || name == "move_layer") return "";
    auto chars = std::ranges::count_if(l->text, [](unsigned char c) { return (c & 0xC0) != 0x80; });
    if (chars * l->size * 0.55 > l->w || l->size > l->h) return "text would not fit its box";
    if (double c = contrast(l->color, doc.background); c < 3.0) {
        char buf[64];
        std::snprintf(buf, sizeof buf, "contrast %.1f to 1 is under 3 to 1", c);
        return buf;
    }
    return "";
}

std::string unfence(std::string_view reply, std::vector<std::string>& notes) {
    auto trim = [](std::string_view s) {
        const auto a = s.find_first_not_of(" \t\r\n");
        if (a == std::string_view::npos) return std::string_view{};
        return s.substr(a, s.find_last_not_of(" \t\r\n") - a + 1);
    };
    std::string_view s = trim(reply);
    if (s.starts_with("```") && s.ends_with("```") && s.size() >= 6) {
        const auto nl = s.find('\n');
        if (nl != std::string_view::npos && nl < s.size() - 3) {
            s = trim(s.substr(nl + 1, s.size() - 3 - nl - 1));
            notes.emplace_back("removed a code fence around the reply");
        }
    }
    return std::string(s);
}

}

bool parse_strict(std::string_view text, Json& out, std::string& error) {
    int depth = 0;
    bool in_string = false, escaped = false;
    for (char c : text) {
        if (in_string) {
            if (escaped) escaped = false;
            else if (c == '\\') escaped = true;
            else if (c == '"') in_string = false;
        } else if (c == '"') {
            in_string = true;
        } else if (c == '{' || c == '[') {
            if (++depth > kMaxDepth) return error = "nested too deeply", false;
        } else if (c == '}' || c == ']') {
            --depth;
        }
    }
    std::vector<std::set<std::string>> keys;
    bool duplicate = false;
    Json parsed = Json::parse(
        text,
        [&](int, Json::parse_event_t event, Json& value) {
            if (event == Json::parse_event_t::object_start) keys.emplace_back();
            else if (event == Json::parse_event_t::object_end) keys.pop_back();
            else if (event == Json::parse_event_t::key && !keys.back().insert(value.get<std::string>()).second)
                duplicate = true;
            return true;
        },
        false);
    if (parsed.is_discarded()) return error = "not valid JSON", false;
    if (duplicate) return error = "a key appears twice", false;
    out = std::move(parsed);
    return true;
}

Outcome run(std::string_view reply, const Document& start, const Policy& policy) {
    Outcome out;
    out.status = "refused";
    out.document = start;
    auto refuse = [&](Step step, const char* stage, std::string detail) {
        step.stage = stage;
        step.detail = std::move(detail);
        out.steps.push_back(std::move(step));
        out.document = start;
        out.exports.clear();
        out.status = "refused";
        return out;
    };

    if (reply.size() > kMaxReply) return refuse({}, "parse", "reply is over 8 KB");
    Json plan;
    std::string error;
    if (!parse_strict(unfence(reply, out.notes), plan, error)) return refuse({}, "parse", error);
    if (!plan.is_object() || plan.size() != 1 || !plan.contains("actions") || !plan["actions"].is_array())
        return refuse({}, "schema", "the reply must be {\"actions\": [...]}");
    const Json& actions = plan["actions"];
    if (actions.empty() || actions.size() > kMaxActions) return refuse({}, "schema", "1 to 12 actions are allowed");

    bool waiting = false;
    for (const Json& action : actions) {
        Step step;
        if (!action.is_object() || action.size() != 2 || !action.contains("tool") || !action["tool"].is_string() ||
            !action.contains("args"))
            return refuse(step, "schema", "each action needs exactly tool and args");
        const auto name = action["tool"].get<std::string>();
        const Json& args = action["args"];
        step.tool = clip(name);
        const auto it = tools().find(name);
        if (it == tools().end()) return refuse(step, "tool", "there is no such tool");
        const Tool& tool = it->second;
        if (auto e = check_schema(tool, args); !e.empty()) return refuse(step, "schema", e);
        if (args.contains("layer")) step.layer = clip(args["layer"].get<std::string>());
        if (!policy.grants.contains(tool.capability))
            return refuse(step, "capability", std::string("this session may not ") + tool.capability);
        if (auto e = check_preconditions(name, args, out.document); !e.empty()) return refuse(step, "precondition", e);
        apply(name, args, out);
        if (auto e = check_result(name, args, out.document); !e.empty()) return refuse(step, "result", e);
        step.ok = true;
        if (tool.confirm && !policy.approved) {
            waiting = true;
            step.stage = "approval";
            step.detail = "waits for a person to approve";
        } else {
            step.stage = "done";
            step.detail = "passed every check";
        }
        out.steps.push_back(std::move(step));
    }
    if (waiting) {
        out.status = "needs_approval";
        out.document = start;
        out.exports.clear();
    } else {
        out.status = "committed";
    }
    return out;
}

Json to_json(const Outcome& o) {
    Json steps = Json::array();
    for (const auto& s : o.steps)
        steps.push_back({{"tool", s.tool}, {"layer", s.layer}, {"stage", s.stage}, {"ok", s.ok}, {"detail", s.detail}});
    return {{"status", o.status}, {"steps", steps}, {"notes", o.notes}, {"document", to_json(o.document)},
            {"exports", o.exports}};
}

}
