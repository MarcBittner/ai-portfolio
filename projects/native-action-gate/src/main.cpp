#include "gate/app.hpp"
#include "gate/server.hpp"

#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>

int main(int argc, char** argv) {
    if (argc > 1 && std::strcmp(argv[1], "eval") == 0) {
        const auto report = gate::evaluate();
        std::cout << report.dump(2) << '\n';
        return report["passed"] == report["total"] ? 0 : 1;
    }
    const char* file = std::getenv("PAGE");
    std::ifstream in(file ? file : "static/index.html", std::ios::binary);
    if (!in) {
        std::cerr << "cannot read the page\n";
        return 1;
    }
    const std::string page{std::istreambuf_iterator<char>(in), {}};
    const char* port = std::getenv("PORT");
    return gate::serve(port ? std::atoi(port) : 8080, page);
}
