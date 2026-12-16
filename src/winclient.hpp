#pragma once
#include "client.hpp"
#include <winhttp.h>
#include <random>
namespace hn {
class WindowsClient {
    struct Handle {
        HINTERNET value = nullptr;
        ~Handle() {
            if (value) WinHttpCloseHandle(value);
        }
    };
    Handle session, connection;
    std::wstring pathQuery, headers;
    DWORD flags = 0;
    Client client;
    // Last member: an in-flight call completes before its handles are closed.
    std::future<string> pending;
    string exchange(const string& payload) const {
        Handle call{WinHttpOpenRequest(connection.value, L"POST", pathQuery.c_str(), nullptr,
                                       WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, flags)};
        DWORD policy = WINHTTP_OPTION_REDIRECT_POLICY_NEVER;
        require(call.value &&
                    WinHttpSetOption(call.value, WINHTTP_OPTION_REDIRECT_POLICY, &policy, sizeof(policy)),
                "Cannot start server request");
        const DWORD length = DWORD(payload.size());
        require(WinHttpSendRequest(call.value, headers.c_str(), DWORD(headers.size()),
                                   const_cast<char*>(payload.data()), length, length, 0) &&
                    WinHttpReceiveResponse(call.value, nullptr),
                "Game server connection failed");
        DWORD code = 0, size = sizeof(code);
        require(WinHttpQueryHeaders(call.value, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, nullptr,
                                    &code, &size, nullptr),
                "Missing HTTP status");
        require(code == 200, "Game server HTTP " + std::to_string(code));
        string result;
        for (;;) {
            char buf[16384];
            DWORD n = 0;
            require(WinHttpReadData(call.value, buf, sizeof(buf), &n), "Network read failed");
            if (!n) return result;
            require(result.size() + n <= 8388608, "Oversized server snapshot");
            result.append(buf, n);
        }
    }

  public:
    int zone() const { return client.zone; }
    int updates = 0;
    bool resumed = false;
    explicit WindowsClient(const string& address, World& w, const string& profile) {
        auto origin = path(address).wstring();
        URL_COMPONENTS url{};
        url.dwStructSize = sizeof(url);
        url.dwHostNameLength = url.dwUrlPathLength = url.dwExtraInfoLength = DWORD(-1);
        require(WinHttpCrackUrl(origin.c_str(), 0, 0, &url), "Bad game server URL");
        require(url.nScheme == INTERNET_SCHEME_HTTP || url.nScheme == INTERNET_SCHEME_HTTPS,
                "HTTP(S) required");
        if (url.nScheme == INTERNET_SCHEME_HTTPS) flags = WINHTTP_FLAG_SECURE;
        std::wstring host(url.lpszHostName, url.dwHostNameLength);
        pathQuery.assign(url.lpszUrlPath, url.dwUrlPathLength);
        if (url.dwExtraInfoLength) pathQuery.append(url.lpszExtraInfo, url.dwExtraInfoLength);
        session.value = WinHttpOpen(L"Haeon/0.12", WINHTTP_ACCESS_TYPE_NO_PROXY, nullptr, nullptr, 0);
        require(session.value && WinHttpSetTimeouts(session.value, 4000, 4000, 5000, 9000),
                "Cannot open HTTP transport");
        connection.value = WinHttpConnect(session.value, host.c_str(), url.nPort, 0);
        require(connection.value != nullptr, "Cannot reach game server");
        headers = L"Content-Type: application/json\r\nX-Haeon-Profile: ";
        if (profile.empty()) {
            std::random_device entropy;
            for (int j = 0; j < 64; ++j)
                headers.push_back(L"0123456789abcdef"[entropy() % 16]);
            headers += L"\r\nX-Haeon-Temporary: 1";
        } else {
            auto key = bytesOf(path(profile));
            require(key.size() == 64 && key.find_first_not_of("0123456789abcdef") == string::npos,
                    "Invalid private profile");
            for (char c : key)
                headers.push_back(wchar_t(c));
        }
        headers += L"\r\n";
        auto initial = exchange(client.request(w));
        client.receive(w, initial);
        resumed = J::parse(initial).yes("resumed");
        updates = 1;
    }
    void poll(World& w, const Input& keys, int goal) {
        client.sample(keys);
        if (pending.valid()) {
            if (pending.wait_for(std::chrono::milliseconds(0)) != std::future_status::ready) return;
            client.receive(w, pending.get());
            ++updates;
        }
        if (!goal || updates < goal)
            pending = std::async(std::launch::async,
                                 [this, payload = client.request(w)]() { return exchange(payload); });
    }
};
} // namespace hn
