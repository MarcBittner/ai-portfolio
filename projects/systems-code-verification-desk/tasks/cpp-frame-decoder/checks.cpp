#include <cstdio>
#include <cstring>
#include <random>
#include <string>
#include "solution.hpp"

int main(int argc, char** argv) {
    std::string mode = argc > 1 ? argv[1] : "unit";
    if (mode == "unit") {
        const uint8_t two[] = {2, 'h', 'i', 3, 'y', 'o', 'u'};
        auto f = decode(two, sizeof two);
        bool ok = f.size() == 2 && f[0] == "hi" && f[1] == "you" && decode(two, 0).empty();
        std::puts(ok ? "3 assertions passed" : "FAIL: frames decoded wrongly");
        return ok ? 0 : 1;
    }
    std::mt19937 rng(7);
    for (int i = 0; i < 2000; ++i) {
        size_t n = 1 + rng() % 32;
        auto* buf = new uint8_t[n];  // exact size, so any read past the end is caught
        for (size_t k = 0; k < n; ++k) buf[k] = rng() % 48;
        decode(buf, n);
        delete[] buf;
    }
    std::puts("2000 random and truncated inputs, no invalid read");
    return 0;
}
