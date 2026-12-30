#pragma once
#include "gate/engine.hpp"

namespace gate {

struct Case {
    const char *id, *title, *request, *reply;
    std::vector<const char*> grants;
    bool approved;
    const char *status, *stage;
};

const std::vector<Case>& cases();
Json evaluate();

struct Response {
    int status;
    std::string type, body;
};

Response handle(std::string_view method, std::string_view path, std::string_view body, std::string_view page);

}
