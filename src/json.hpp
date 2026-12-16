#pragma once
#include <charconv>
#include <sstream>
#include <iomanip>
#include <climits>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <variant>
#include <vector>

namespace hn {
namespace fs = std::filesystem;
using std::string;
using std::vector;

inline void require(bool ok, const string& reason) {
    if (!ok) throw std::runtime_error(reason);
}

// The same value type carries authoring data, replay actions and RPC replies.
// Objects serialize in sorted order for reproducible state comparisons.
class J {
  public:
    using Dict = std::map<string, J, std::less<>>;
    using Array = vector<J>;
    using Pair = std::pair<const string, J>;
    std::variant<std::monostate, bool, double, string, Array, Dict> value;
    J() = default;
    J(bool b) : value(b) {}
    J(double d) : value(d) {}
    J(float f) : value(double(f)) {}
    J(int n) : value(double(n)) {}
#if SIZE_MAX > UINT_MAX
    J(unsigned n) : value(double(n)) {}
#endif
    J(size_t n) : value(double(n)) {}
    J(const char* s) : value(string(s)) {}
    J(string s) : value(std::move(s)) {}
    J(Array a) : value(std::move(a)) {}
    J(Dict o) : value(std::move(o)) {}
    J(std::initializer_list<Pair> pairs) : value(Dict(pairs)) {}
    static J obj() { return Dict{}; }
    static J list() { return Array{}; }
    bool operator==(const J&) const = default;
    bool null() const { return value.index() == 0; }
    bool number() const { return value.index() == 2; }
    bool array() const { return value.index() == 4; }
    bool object() const { return value.index() == 5; }
    double real(double def = 0) const {
        auto p = std::get_if<double>(&value);
        return p ? *p : def;
    }
    float f(float def = 0) const { return (float)real(def); }
    string text(string def = "") const {
        auto p = std::get_if<string>(&value);
        return p ? *p : def;
    }
    bool flag(bool def = false) const {
        auto p = std::get_if<bool>(&value);
        return p ? *p : def;
    }
    const Array& items() const {
        static const Array empty;
        return array() ? std::get<Array>(value) : empty;
    }
    const Dict& fields() const {
        static const Dict empty;
        return object() ? std::get<Dict>(value) : empty;
    }
    Array& elements() {
        if (null()) value = Array{};
        return std::get<Array>(value);
    }
    Dict& members() {
        if (null()) value = Dict{};
        return std::get<Dict>(value);
    }
    size_t size() const { return array() ? items().size() : fields().size(); }
    bool has(std::string_view k) const { return fields().contains(k); }
    const J& at(std::string_view k) const {
        static const J none;
        const auto& o = fields();
        auto it = o.find(k);
        return it == o.end() ? none : it->second;
    }
    const J& operator[](size_t i) const {
        static const J none;
        return i < items().size() ? items()[i] : none;
    }
    J& operator[](const string& s) { return members()[s]; }
    void push(J j) { elements().emplace_back(std::move(j)); }
    void erase(const string& k) { members().erase(k); }
    float num(std::string_view k, float d = 0) const { return at(k).f(d); }
    int integer(std::string_view k, int d = 0) const { return static_cast<int>(at(k).real(d)); }
    string str(std::string_view k, string d = "") const { return at(k).text(d); }
    bool yes(std::string_view k, bool d = false) const { return at(k).flag(d); }
    string dump() const {
        string out;
        append(out);
        return out;
    }
    static J parse(std::string_view data);

  private:
    static void quote(string& out, const string& s) {
        constexpr char digits[] = "0123456789abcdef";
        out += '"';
        for (unsigned char c : s) {
            if (c < 32) {
                out += "\\u00";
                out += digits[c >> 4];
                out += digits[c & 15];
            } else {
                if (c == '\\' || c == '"') out += '\\';
                out += char(c);
            }
        }
        out += '"';
    }
    void append(string& out) const {
        switch (value.index()) {
        case 0:
            out += "null";
            break;
        case 1:
            out += flag() ? "true" : "false";
            break;
        case 2: {
            char buf[48];
            auto d = real();
            require(std::isfinite(d), "Non-finite JSON value");
#if defined(__ANDROID__) || defined(__APPLE__)
            std::ostringstream os;
            os.imbue(std::locale::classic());
            os << std::setprecision(17) << d;
            out += os.str();
#else
            auto end = std::to_chars(buf, buf + sizeof(buf), d);
            out.append(buf, end.ptr);
#endif
            break;
        }
        case 3:
            quote(out, std::get<string>(value));
            break;
        case 4: {
            out += '[';
            bool next = false;
            for (auto& v : items()) {
                if (next) out += ',';
                next = true;
                v.append(out);
            }
            out += ']';
            break;
        }
        case 5: {
            out += '{';
            bool next = false;
            for (auto& [k, v] : fields()) {
                if (next) out += ',';
                next = true;
                quote(out, k);
                out += ':';
                v.append(out);
            }
            out += '}';
            break;
        }
        }
    }
};
using A = J::Array;
class Reader {
    std::string_view s;
    size_t i = 0;
    [[noreturn]] void fail() const { throw std::runtime_error("Invalid JSON at byte " + std::to_string(i)); }
    char take() {
        if (i >= s.size()) fail();
        return s[i++];
    }
    char peek() const { return i < s.size() ? s[i] : 0; }
    void spaces() {
        while (peek() == ' ' || peek() == '\t' || peek() == '\n' || peek() == '\r')
            ++i;
    }
    unsigned quad() {
        unsigned n = 0;
        for (int k = 0; k < 4; k++) {
            char c = take();
            n *= 16;
            if (c >= '0' && c <= '9')
                n += c - '0';
            else if (c >= 'A' && c <= 'F')
                n += c - 'A' + 10;
            else if (c >= 'a' && c <= 'f')
                n += c - 'a' + 10;
            else
                fail();
        }
        return n;
    }
    string quoted() {
        string r;
        if (take() != '"') fail();
        for (;;) {
            unsigned char c = take();
            if (c == '"') return r;
            if (c < 32) fail();
            if (c != '\\') {
                r += char(c);
                continue;
            }
            c = take();
            if (c == 'u') {
                unsigned n = quad();
                if (n >= 0xd800 && n < 0xdc00) {
                    if (take() != '\\' || take() != 'u') fail();
                    unsigned lo = quad();
                    if (lo < 0xdc00 || lo >= 0xe000) fail();
                    n = 65536 + ((n - 0xd800) << 10) + lo - 0xdc00;
                } else if (n >= 0xdc00 && n < 0xe000)
                    fail();
                if (n < 128)
                    r += char(n);
                else {
                    int bytes = n < 2048 ? 2 : n < 65536 ? 3 : 4;
                    r += char((256 - (1 << (8 - bytes))) | (n >> (6 * (bytes - 1))));
                    for (int b = bytes - 2; b >= 0; --b)
                        r += char(0x80 | ((n >> (6 * b)) & 63));
                }
            } else {
                auto p = std::string_view("\"\\/bfnrt").find(char(c));
                if (p == std::string_view::npos) fail();
                r += "\"\\/\b\f\n\r\t"[p];
            }
        }
    }
    J read(int depth) {
        if (depth > 128) fail();
        spaces();
        char c = peek();
        if (c == '"') return quoted();
        if (c == '{' || c == '[') {
            ++i;
            char end = c == '{' ? '}' : ']';
            J r = c == '{' ? J::obj() : J::list();
            spaces();
            if (peek() == end) {
                ++i;
                return r;
            }
            for (;;) {
                spaces();
                if (c == '{') {
                    auto k = quoted();
                    spaces();
                    if (take() != ':' || r.has(k)) fail();
                    r.members().emplace(std::move(k), read(depth + 1));
                } else
                    r.push(read(depth + 1));
                spaces();
                char sep = take();
                if (sep == end) return r;
                if (sep != ',') fail();
            }
        }
        if (s.substr(i, 4) == "true") {
            i += 4;
            return true;
        }
        if (s.substr(i, 4) == "null") {
            i += 4;
            return J{};
        }
        if (s.substr(i, 5) == "false") {
            i += 5;
            return false;
        }
        if (c != '-' && (c < '0' || c > '9')) fail();
        double d = 0;
#if defined(__ANDROID__) || defined(__APPLE__)
        size_t start = i;
        while (i < s.size() && std::string_view("-0123456789eE+.").find(s[i]) != std::string_view::npos)
            ++i;
        std::istringstream parser(string(s.substr(start, i - start)));
        parser.imbue(std::locale::classic());
        if (!(parser >> d) || !parser.eof() || !std::isfinite(d)) fail();
#else
        auto ret = std::from_chars(s.data() + i, s.data() + s.size(), d);
        if (ret.ec != std::errc{} || !std::isfinite(d)) fail();
        i = ret.ptr - s.data();
#endif
        return d;
    }

  public:
    explicit Reader(std::string_view txt) : s(txt) {}
    J parse() {
        if (s.substr(0, 3) == "\xef\xbb\xbf") i = 3;
        J r = read(0);
        spaces();
        if (i != s.size()) fail();
        return r;
    }
};
inline J J::parse(std::string_view data) {
    return Reader(data).parse();
}
inline fs::path path(const string& s) {
    return fs::path(std::u8string(s.begin(), s.end()));
}
inline string utf8(const fs::path& p) {
    auto bytes = p.u8string();
    return string(bytes.begin(), bytes.end());
}
inline string bytesOf(const fs::path& file) {
    std::ifstream stream(file, std::ios::binary | std::ios::ate);
    auto size = stream.tellg();
    require(stream.good() && size >= 0 && size <= (std::streamoff(1) << 31), "Cannot read " + utf8(file));
    string data(static_cast<size_t>(size), '\0');
    stream.seekg(0);
    stream.read(data.data(), data.size());
    require(!stream.fail(), "Short read " + utf8(file));
    return data;
}
inline J readJson(const fs::path& p) {
    return J::parse(bytesOf(p));
}
inline void writeJson(const fs::path& p, const J& doc) {
    fs::path tmp = p;
    tmp += ".tmp";
    std::ofstream f(tmp, std::ios::binary);
    f << doc.dump();
    f.close();
    require(bool(f), "Write failed " + utf8(p));
    fs::rename(tmp, p);
}
} // namespace hn
