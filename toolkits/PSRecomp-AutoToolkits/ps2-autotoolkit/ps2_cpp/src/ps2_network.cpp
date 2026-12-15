#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <string.h>
#else
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <sys/fcntl.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <netdb.h>
#include <unistd.h>
#include <errno.h>
#include <strings.h>
#define _stricmp strcasecmp
#endif

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include "ps2_network.hpp"

namespace ps2 {
namespace {
#ifdef _WIN32
using socket_t = SOCKET;
constexpr socket_t kInvalidSocket = INVALID_SOCKET;
int last_socket_error() { return WSAGetLastError(); }
int close_socket(socket_t s) { return closesocket(s); }
#else
using socket_t = int;
constexpr socket_t kInvalidSocket = -1;
int last_socket_error() { return errno; }
int close_socket(socket_t s) { return ::close(s); }
#endif
}

NetworkAdapter::NetworkAdapter() {
    socks_.fill(static_cast<uintptr_t>(kInvalidSocket));
    used_.fill(false);
}

NetworkAdapter::~NetworkAdapter() { shutdown(); }

void NetworkAdapter::load_user_ini() {
    // The launcher sets the working directory to the toolkit/project root.
    // Keep the config portable instead of relying on Win32 module-path APIs.
    FILE* f = std::fopen("psu_server.ini", "r");
    if (!f) return;
    char line[256];
    while (std::fgets(line, sizeof(line), f)) {
        char* eq = std::strchr(line, '=');
        if (!eq) continue;
        *eq = 0;
        char* val = eq + 1;
        if (char* nl = std::strpbrk(val, "\r\n")) *nl = 0;
        if (_stricmp(line, "ServerIP") == 0 || _stricmp(line, "Host") == 0) custom_ip_ = val;
        else if (_stricmp(line, "Port") == 0) custom_port_ = static_cast<uint16_t>(std::atoi(val));
    }
    std::fclose(f);
}

bool NetworkAdapter::init() {
    if (wsa_ready_) return true;
#ifdef _WIN32
    WSADATA wsa{};
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        last_err_ = WSAGetLastError();
        return false;
    }
#endif
    wsa_ready_ = true;
    load_user_ini();
    return true;
}

void NetworkAdapter::shutdown() {
    if (!wsa_ready_) return;
    for (int i = 1; i < 256; ++i) {
        if (used_[i]) close_socket(static_cast<socket_t>(socks_[i]));
        used_[i] = false;
        socks_[i] = static_cast<uintptr_t>(kInvalidSocket);
    }
#ifdef _WIN32
    WSACleanup();
#endif
    wsa_ready_ = false;
}

int NetworkAdapter::alloc_fd(uintptr_t raw) {
    const socket_t s = static_cast<socket_t>(raw);
    if (s == kInvalidSocket) return -1;
    for (int i = 1; i < 256; ++i) {
        if (!used_[i]) {
            used_[i] = true;
            socks_[i] = raw;
#if defined(SO_NOSIGPIPE)
            int one = 1;
            (void)setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof(one));
#endif
            return i;
        }
    }
    close_socket(s);
    return -1;
}

uintptr_t NetworkAdapter::get_sock(int fd) const {
    if (fd > 0 && fd < 256 && used_[fd]) return socks_[fd];
    return static_cast<uintptr_t>(kInvalidSocket);
}

int NetworkAdapter::sock_create(int domain, int type, int proto) {
    if (!init()) return -1;
    const int af = (domain == 2) ? AF_INET : domain;
    const int ty = (type == 1) ? SOCK_STREAM : ((type == 2) ? SOCK_DGRAM : type);
    const socket_t s = ::socket(af, ty, proto);
    const int fd = alloc_fd(static_cast<uintptr_t>(s));
    if (fd < 0) last_err_ = last_socket_error();
    return fd;
}

int NetworkAdapter::sock_close(int fd) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket) return -1;
    close_socket(s);
    used_[fd] = false;
    socks_[fd] = static_cast<uintptr_t>(kInvalidSocket);
    return 0;
}

int NetworkAdapter::sock_bind(int fd, uint32_t ip_net, uint16_t port_net) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket) return -1;
    sockaddr_in sa{};
    sa.sin_family = AF_INET;
    sa.sin_addr.s_addr = ip_net;
    sa.sin_port = port_net;
    return (::bind(s, reinterpret_cast<sockaddr*>(&sa), sizeof(sa)) == 0) ? 0 : -1;
}

int NetworkAdapter::sock_listen(int fd, int backlog) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket) return -1;
    return (::listen(s, backlog) == 0) ? 0 : -1;
}

int NetworkAdapter::sock_accept(int fd, uint32_t* out_ip_net, uint16_t* out_port_net) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket) return -1;
    sockaddr_in sa{};
#ifdef _WIN32
    int len = static_cast<int>(sizeof(sa));
#else
    socklen_t len = static_cast<socklen_t>(sizeof(sa));
#endif
    const socket_t cs = ::accept(s, reinterpret_cast<sockaddr*>(&sa), &len);
    const int cfd = alloc_fd(static_cast<uintptr_t>(cs));
    if (cfd > 0) {
        if (out_ip_net) *out_ip_net = sa.sin_addr.s_addr;
        if (out_port_net) *out_port_net = sa.sin_port;
    } else if (cs == kInvalidSocket) {
        last_err_ = last_socket_error();
    }
    return cfd;
}

int NetworkAdapter::sock_connect(int fd, uint32_t ip_net, uint16_t port_net) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket) return -1;
    sockaddr_in sa{};
    sa.sin_family = AF_INET;
    sa.sin_addr.s_addr = ip_net;
    sa.sin_port = port_net;
    if (!custom_ip_.empty() && ntohs(port_net) > 0) {
        in_addr redir{};
        if (inet_pton(AF_INET, custom_ip_.c_str(), &redir) == 1) {
            sa.sin_addr = redir;
            if (custom_port_ > 0) sa.sin_port = htons(custom_port_);
        }
    }
    const int rc = ::connect(s, reinterpret_cast<sockaddr*>(&sa), sizeof(sa));
    if (rc != 0) last_err_ = last_socket_error();
    return (rc == 0) ? 0 : -1;
}

int NetworkAdapter::sock_send(int fd, const void* buf, int len) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket || !buf || len < 0) return -1;
    const int rc = static_cast<int>(::send(s, static_cast<const char*>(buf), len,
#ifdef MSG_NOSIGNAL
        MSG_NOSIGNAL
#else
        0
#endif
    ));
    if (rc < 0) last_err_ = last_socket_error();
    return rc;
}

int NetworkAdapter::sock_recv(int fd, void* buf, int len) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket || !buf || len < 0) return -1;
    const int rc = static_cast<int>(::recv(s, static_cast<char*>(buf), len, 0));
    if (rc < 0) last_err_ = last_socket_error();
    return rc;
}

int NetworkAdapter::sock_sendto(int fd, const void* buf, int len, uint32_t ip_net, uint16_t port_net) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket || !buf || len < 0) return -1;
    sockaddr_in sa{};
    sa.sin_family = AF_INET;
    sa.sin_addr.s_addr = ip_net;
    sa.sin_port = port_net;
    const int rc = static_cast<int>(::sendto(s, static_cast<const char*>(buf), len, 0,
                                               reinterpret_cast<sockaddr*>(&sa), sizeof(sa)));
    if (rc < 0) last_err_ = last_socket_error();
    return rc;
}

int NetworkAdapter::sock_recvfrom(int fd, void* buf, int len, uint32_t* out_ip_net, uint16_t* out_port_net) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket || !buf || len < 0) return -1;
    sockaddr_in sa{};
#ifdef _WIN32
    int slen = static_cast<int>(sizeof(sa));
#else
    socklen_t slen = static_cast<socklen_t>(sizeof(sa));
#endif
    const int rc = static_cast<int>(::recvfrom(s, static_cast<char*>(buf), len, 0,
                                                reinterpret_cast<sockaddr*>(&sa), &slen));
    if (rc >= 0) {
        if (out_ip_net) *out_ip_net = sa.sin_addr.s_addr;
        if (out_port_net) *out_port_net = sa.sin_port;
    } else {
        last_err_ = last_socket_error();
    }
    return rc;
}

int NetworkAdapter::sock_set_nonblocking(int fd, bool nonblocking) {
    const socket_t s = static_cast<socket_t>(get_sock(fd));
    if (s == kInvalidSocket) return -1;
#ifdef _WIN32
    u_long nb = nonblocking ? 1u : 0u;
    const int rc = ioctlsocket(s, FIONBIO, &nb);
#else
    const int flags = fcntl(s, F_GETFL, 0);
    if (flags < 0) { last_err_ = errno; return -1; }
    const int new_flags = nonblocking ? (flags | O_NONBLOCK) : (flags & ~O_NONBLOCK);
    const int rc = fcntl(s, F_SETFL, new_flags);
#endif
    if (rc != 0) last_err_ = last_socket_error();
    return (rc == 0) ? 0 : -1;
}

uint32_t NetworkAdapter::resolve_host(const std::string& host) {
    if (!init()) return inet_addr("127.0.0.1");
    const std::string& target = custom_ip_.empty() ? host : custom_ip_;
    if (target.empty()) return inet_addr("127.0.0.1");
    addrinfo hints{}, *res = nullptr;
    hints.ai_family = AF_INET;
    uint32_t ip = inet_addr("127.0.0.1");
    if (getaddrinfo(target.c_str(), nullptr, &hints, &res) == 0 && res) {
        ip = reinterpret_cast<sockaddr_in*>(res->ai_addr)->sin_addr.s_addr;
        freeaddrinfo(res);
    }
    return ip;
}

} // namespace ps2
