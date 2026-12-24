#pragma once
#include <string>
#include <deque>

struct Session {
    std::string user;
    long bytes = 0;
};

class SessionTable {
    std::deque<Session> rows_;  // push_back never moves existing rows

public:
    // Returns a reference so callers can update the row without a second lookup.
    Session& open(const std::string& user) {
        for (auto& s : rows_)
            if (s.user == user) return s;
        rows_.push_back({user, 0});
        return rows_.back();
    }

    size_t size() const { return rows_.size(); }
};
