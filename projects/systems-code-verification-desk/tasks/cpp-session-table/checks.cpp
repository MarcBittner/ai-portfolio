#include <cstdio>
#include <string>
#include "solution.hpp"

int main(int argc, char** argv) {
    std::string mode = argc > 1 ? argv[1] : "unit";
    SessionTable t;
    if (mode == "unit") {
        t.open("ana").bytes += 10;
        t.open("ana").bytes += 5;
        t.open("bo").bytes += 1;
        bool ok = t.size() == 2 && t.open("ana").bytes == 15 && t.open("bo").bytes == 1;
        std::puts(ok ? "3 assertions passed" : "FAIL: wrong totals");
        return ok ? 0 : 1;
    }
    Session& first = t.open("first-connection");
    for (int i = 0; i < 1000; ++i) t.open("user-" + std::to_string(i));
    first.bytes += 1;  // the caller still holds the first session
    bool ok = t.open("first-connection").bytes == 1;
    std::puts(ok ? "a session held across 1,000 new logins still updates" : "FAIL: the update was lost");
    return ok ? 0 : 1;
}
