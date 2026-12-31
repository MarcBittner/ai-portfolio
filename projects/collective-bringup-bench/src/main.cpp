#include "bench/bench.hpp"

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>

int main() {
    const char* file = std::getenv("PAGE");
    std::ifstream in(file ? file : "static/index.html", std::ios::binary);
    if (!in) {
        std::cerr << "cannot read the page\n";
        return 1;
    }
    const std::string page{std::istreambuf_iterator<char>(in), {}};
    const char* port = std::getenv("PORT");
    return bench::serve(port ? std::atoi(port) : 8080, page);
}
