#pragma once
#include "json.hpp"
namespace hn {
inline void verify(const J& checks, const J& report) {
    for (auto& [field, want] : checks.fields()) {
        const J* got = &report;
        size_t begin = 0;
        for (;;) {
            auto end = field.find('.', begin);
            string key = field.substr(begin, end - begin);
            if (got->array())
                got = &(*got)[std::stoul(key)];
            else
                got = &got->at(key);
            if (end == string::npos) break;
            begin = end + 1;
        }
        bool ok = want.has("near") ? got->number() && fabs(got->real() - want.at("near").real()) <=
                                                          want.at("tolerance").real(.01)
                                   : want == *got;
        require(ok, "Assertion failed at " + field + ", expected " + want.dump() + ", observed " + got->dump());
    }
}
} // namespace hn
