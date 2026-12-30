#include "gate/app.hpp"

namespace gate {
namespace {

Response json(int status, const Json& body) {
    return {status, "application/json", body.dump(-1, ' ', false, Json::error_handler_t::replace)};
}

Response bad(const std::string& field, const std::string& why) {
    return json(400, {{"error", {{"field", field}, {"message", why}}}});
}

}

Response handle(std::string_view method, std::string_view path, std::string_view body, std::string_view page) {
    const bool get = method == "GET" || method == "HEAD";
    if (get && path == "/") return {200, "text/html; charset=utf-8", std::string(page)};
    if (get && path == "/health") return json(200, {{"ok", true}});
    if (get && path == "/api/eval") return json(200, evaluate());
    if (get && path == "/api/cases") {
        Json list = Json::array();
        for (const Case& c : cases())
            list.push_back({{"id", c.id}, {"title", c.title}, {"request", c.request}, {"reply", c.reply},
                            {"grants", Json(c.grants)}});
        return json(200, {{"cases", list}, {"document", to_json(sample_document())}});
    }
    if (path != "/api/run") return json(404, {{"error", {{"field", "path"}, {"message", "not found"}}}});
    if (method != "POST") return json(405, {{"error", {{"field", "method"}, {"message", "use POST"}}}});

    // The envelope holds the reply as a string, so the reply is parsed by the gate alone.
    Json in;
    std::string error;
    if (!parse_strict(body, in, error)) return bad("body", error);
    if (!in.is_object()) return bad("body", "must be an object");
    if (!in.contains("reply") || !in["reply"].is_string()) return bad("reply", "must be a string");
    Policy policy{{}, false};
    if (in.contains("grants")) {
        if (!in["grants"].is_array()) return bad("grants", "must be a list");
        for (const auto& g : in["grants"]) {
            if (g != "edit" && g != "delete" && g != "export") return bad("grants", "allowed: edit, delete, export");
            policy.grants.insert(g.get<std::string>());
        }
    }
    if (in.contains("approved")) {
        if (!in["approved"].is_boolean()) return bad("approved", "must be true or false");
        policy.approved = in["approved"].get<bool>();
    }
    return json(200, to_json(run(in["reply"].get<std::string>(), sample_document(), policy)));
}

}
