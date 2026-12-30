#pragma once
#include <string>

namespace gate {

// Blocks until SIGINT or SIGTERM.
int serve(int port, const std::string& page);

}
