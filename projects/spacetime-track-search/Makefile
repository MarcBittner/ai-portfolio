CXX ?= g++
CXXFLAGS = -std=c++20 -O3 -Wall -Wextra -Werror -pthread
HTTPLIB_URL = https://raw.githubusercontent.com/yhirose/cpp-httplib/v0.18.3/httplib.h
HTTPLIB_SHA = a0a0c13dc086663863dbe6730a19716f7d3744904b6205496e8301750814dbd5

build/trackd: src/main.cpp src/engine.hpp src/world.hpp third_party/httplib.h
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -isystem third_party $< -o $@

build/engine_test: tests/engine_test.cpp src/engine.hpp src/world.hpp
	@mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

third_party/httplib.h:
	@mkdir -p third_party
	curl -sSfL $(HTTPLIB_URL) -o $@.part
	echo "$(HTTPLIB_SHA)  $@.part" | sha256sum -c -
	mv $@.part $@

test: build/engine_test
	./build/engine_test

run: build/trackd
	./build/trackd

.PHONY: test run
