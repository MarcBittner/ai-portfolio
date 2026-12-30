#include "gate/app.hpp"
#include "gate/server.hpp"

#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <cctype>
#include <charconv>
#include <chrono>
#include <condition_variable>
#include <csignal>
#include <deque>
#include <iostream>
#include <mutex>
#include <thread>

namespace gate {
namespace {

constexpr std::size_t kMaxHead = 8192, kMaxBody = 16384, kWorkers = 32, kQueue = 64;

std::atomic<bool> stopping{false};

class Socket {
  public:
    explicit Socket(int fd) : fd_(fd) {}
    ~Socket() {
        if (fd_ >= 0) ::close(fd_);
    }
    Socket(const Socket&) = delete;
    Socket& operator=(const Socket&) = delete;
    int get() const { return fd_; }

  private:
    int fd_;
};

void send_all(int fd, std::string_view data) {
    while (!data.empty()) {
        const auto n = ::send(fd, data.data(), data.size(), MSG_NOSIGNAL);
        if (n <= 0) return;
        data.remove_prefix(static_cast<std::size_t>(n));
    }
}

void reply(int fd, const Response& r, bool head_only) {
    const char* reason = r.status == 200 ? "OK" : r.status == 413 ? "Payload Too Large" : "Error";
    send_all(fd, "HTTP/1.1 " + std::to_string(r.status) + " " + reason + "\r\nContent-Type: " + r.type +
                     "\r\nContent-Length: " + std::to_string(r.body.size()) +
                     "\r\nConnection: close\r\nX-Content-Type-Options: nosniff\r\nCache-Control: no-store\r\n\r\n");
    if (!head_only) send_all(fd, r.body);
}

// A slow sender gets five seconds in total, not five seconds per byte.
void serve_one(int fd, const std::string& page) {
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);
    const timeval limit{5, 0};
    ::setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &limit, sizeof limit);
    std::string in;
    auto read_more = [&] {
        const auto left = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - std::chrono::steady_clock::now());
        pollfd p{fd, POLLIN, 0};
        if (left.count() <= 0 || ::poll(&p, 1, static_cast<int>(left.count())) <= 0) return false;
        char buf[2048];
        const auto n = ::recv(fd, buf, sizeof buf, 0);
        if (n <= 0) return false;
        in.append(buf, static_cast<std::size_t>(n));
        return true;
    };

    std::size_t end;
    while ((end = in.find("\r\n\r\n")) == std::string::npos)
        if (in.size() > kMaxHead || !read_more()) return;

    std::string head = in.substr(0, end);
    const auto sp1 = head.find(' '), sp2 = head.find(' ', sp1 + 1);
    if (sp1 == std::string::npos || sp2 == std::string::npos) return;
    const std::string method = head.substr(0, sp1);
    std::string path = head.substr(sp1 + 1, sp2 - sp1 - 1);
    path = path.substr(0, path.find('?'));

    std::ranges::transform(head, head.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    std::size_t length = 0;
    if (const auto at = head.find("\r\ncontent-length:"); at != std::string::npos) {
        const char* p = head.data() + at + 17;
        const char* last = head.data() + head.size();
        while (p < last && *p == ' ') ++p;
        if (std::from_chars(p, last, length).ec != std::errc{}) return;
    }
    if (length > kMaxBody)
        return reply(fd, {413, "application/json", R"({"error":{"field":"body","message":"too large"}})"}, false);
    while (in.size() < end + 4 + length)
        if (!read_more()) return;

    reply(fd, handle(method, path, std::string_view(in).substr(end + 4, length), page), method == "HEAD");
}

}

int serve(int port, const std::string& page) {
    std::signal(SIGINT, [](int) { stopping = true; });
    std::signal(SIGTERM, [](int) { stopping = true; });

    Socket listener(::socket(AF_INET, SOCK_STREAM, 0));
    const int yes = 1;
    ::setsockopt(listener.get(), SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<uint16_t>(port));
    if (::bind(listener.get(), reinterpret_cast<sockaddr*>(&addr), sizeof addr) != 0 ||
        ::listen(listener.get(), 64) != 0) {
        std::cerr << "cannot listen on port " << port << '\n';
        return 1;
    }

    std::mutex mutex;
    std::condition_variable_any ready;
    std::deque<int> queue;
    std::vector<std::jthread> workers;
    for (std::size_t i = 0; i < kWorkers; ++i)
        workers.emplace_back([&](std::stop_token stop) {
            while (true) {
                int fd;
                {
                    std::unique_lock lock(mutex);
                    if (!ready.wait(lock, stop, [&] { return !queue.empty(); })) return;
                    fd = queue.front();
                    queue.pop_front();
                }
                Socket client(fd);
                try {
                    serve_one(client.get(), page);
                } catch (const std::exception& e) {
                    std::cerr << "request failed: " << e.what() << '\n';
                }
            }
        });

    std::cout << "listening on " << port << std::endl;
    while (!stopping) {
        pollfd p{listener.get(), POLLIN, 0};
        if (::poll(&p, 1, 200) <= 0) continue;
        const int fd = ::accept(listener.get(), nullptr, nullptr);
        if (fd < 0) continue;
        std::unique_lock lock(mutex);
        if (queue.size() >= kQueue) {
            ::close(fd);
            continue;
        }
        queue.push_back(fd);
        lock.unlock();
        ready.notify_one();
    }
    for (auto& w : workers) w.request_stop();
    workers.clear();
    for (int fd : queue) ::close(fd);
    return 0;
}

}
