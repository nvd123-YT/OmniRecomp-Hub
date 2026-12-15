#pragma once
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#pragma comment(lib, "ws2_32.lib")
using XboxSocket = SOCKET;
constexpr XboxSocket XBOX_INVALID_SOCK = INVALID_SOCKET;
#else
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
using XboxSocket = int;
constexpr XboxSocket XBOX_INVALID_SOCK = -1;
#endif

enum class XboxNetBackend : uint8_t {
    XboxOG_Insignia_SystemLink = 1,
    Xbox360_XNet_SystemLink = 2,
    XboxOne_Era_XSAPI_P2P = 3,
    XboxSeries_Scarlett_GDK_P2P = 4,
};

struct XboxNetplayConfig {
    bool enabled = true;
    const char* insignia_macs_host = "macs.insignia.live";
    const char* insignia_as_host = "as.insignia.live";
    uint16_t xbox_og_syslink_port = 3075;
    uint16_t xbox360_xnet_port = 3076;
    uint16_t xboxone_era_port = 3077;
    uint16_t xboxseries_gdk_port = 3078;
    std::array<uint8_t, 6> virtual_mac{0x00, 0x50, 0xF2, 0x77, 0x21, 0x09};
};

// Cross-platform non-blocking UDP tunnel for Insignia, System Link, XNet, Era XSAPI, & Scarlett GDK
class XboxUdpNetplayBridge {
    XboxSocket sock_ = XBOX_INVALID_SOCK;
    uint16_t bound_port_ = 0;

public:
    ~XboxUdpNetplayBridge() { close(); }

    void close() {
        if (sock_ != XBOX_INVALID_SOCK) {
#ifdef _WIN32
            closesocket(sock_);
            WSACleanup();
#else
            ::close(sock_);
#endif
            sock_ = XBOX_INVALID_SOCK;
        }
    }

    bool init(uint16_t port) {
#ifdef _WIN32
        WSADATA wsa{};
        if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) return false;
#endif
        sock_ = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
        if (sock_ == XBOX_INVALID_SOCK) return false;

        int reuse = 1;
        setsockopt(sock_, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&reuse), sizeof(reuse));

        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_addr.s_addr = htonl(INADDR_ANY);
        addr.sin_port = htons(port);
        if (bind(sock_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) {
            close();
            return false;
        }

#ifdef _WIN32
        u_long nonblock = 1;
        ioctlsocket(sock_, FIONBIO, &nonblock);
#else
        int flags = fcntl(sock_, F_GETFL, 0);
        fcntl(sock_, F_SETFL, flags | O_NONBLOCK);
#endif
        bound_port_ = port;
        std::printf("[XBOX NETPLAY] Bound non-blocking UDP tunnel on port %u\n", port);
        return true;
    }

    bool send_packet(const char* peer_ip, uint16_t peer_port, const uint8_t* data, size_t len) {
        if (sock_ == XBOX_INVALID_SOCK || !data || len == 0) return false;
        sockaddr_in dst{};
        dst.sin_family = AF_INET;
        dst.sin_port = htons(peer_port);
        inet_pton(AF_INET, peer_ip, &dst.sin_addr);
        int sent = sendto(sock_, reinterpret_cast<const char*>(data), static_cast<int>(len), 0,
                          reinterpret_cast<sockaddr*>(&dst), sizeof(dst));
        return sent == static_cast<int>(len);
    }

    size_t recv_packet(uint8_t* out_buf, size_t max_len) {
        if (sock_ == XBOX_INVALID_SOCK || !out_buf || max_len == 0) return 0;
        sockaddr_in src{};
#ifdef _WIN32
        int slen = static_cast<int>(sizeof(src));
#else
        socklen_t slen = static_cast<socklen_t>(sizeof(src));
#endif
        int recvd = recvfrom(sock_, reinterpret_cast<char*>(out_buf), static_cast<int>(max_len), 0,
                             reinterpret_cast<sockaddr*>(&src), &slen);
        return recvd > 0 ? static_cast<size_t>(recvd) : 0;
    }
};
