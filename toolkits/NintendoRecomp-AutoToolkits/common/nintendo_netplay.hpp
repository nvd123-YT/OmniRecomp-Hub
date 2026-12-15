#pragma once
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#pragma comment(lib, "ws2_32.lib")
using NinSocket = SOCKET;
constexpr NinSocket NIN_INVALID_SOCK = INVALID_SOCKET;
#else
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
using NinSocket = int;
constexpr NinSocket NIN_INVALID_SOCK = -1;
#endif

enum class NintendoNetBackend : uint8_t {
    GameCube_BBA_LAN = 1,
    DS_NiFi_Wireless = 2,
    Wii_Wiimmfi_WFC = 3,
    WiiU_3DS_Pretendo = 4,
    Switch_LDN_LAN = 5,
};

struct NintendoNetplayConfig {
    bool enabled = true;
    const char* wiimmfi_host = "naswii.wiimmfi.de";
    const char* pretendo_host = "account.pretendo.cc";
    uint16_t gc_bba_udp_port = 11453;
    uint16_t ds_nifi_udp_port = 11454;
    uint16_t wii_wfc_udp_port = 11455;
    uint16_t switch_ldn_udp_port = 11452;
    std::array<uint8_t, 6> virtual_mac{0x00, 0x09, 0xBF, 0x12, 0x34, 0x56};
    void log_connection(const char* platform) const { if (enabled) std::printf("[NINTENDO NETPLAY] %s online bridge active (Wiimmfi=%s | Pretendo=%s)\n", platform, wiimmfi_host, pretendo_host); }
};

// Cross-platform non-blocking UDP tunnel for GameCube BBA, DS NiFi, & Wii WFC
class NintendoUdpBridge {
    NinSocket sock_ = NIN_INVALID_SOCK;
    uint16_t bound_port_ = 0;

public:
    ~NintendoUdpBridge() { close(); }

    void close() {
        if (sock_ != NIN_INVALID_SOCK) {
#ifdef _WIN32
            closesocket(sock_);
            WSACleanup();
#else
            ::close(sock_);
#endif
            sock_ = NIN_INVALID_SOCK;
        }
    }

    bool init(uint16_t port) {
#ifdef _WIN32
        WSADATA wsa{};
        if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) return false;
#endif
        sock_ = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
        if (sock_ == NIN_INVALID_SOCK) return false;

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
        std::printf("[NINTENDO NETPLAY] Bound non-blocking UDP tunnel on port %u\n", port);
        return true;
    }

    bool send_frame(const char* peer_ip, uint16_t peer_port, const uint8_t* frame, size_t len) {
        if (sock_ == NIN_INVALID_SOCK || !frame || len == 0) return false;
        sockaddr_in dst{};
        dst.sin_family = AF_INET;
        dst.sin_port = htons(peer_port);
        inet_pton(AF_INET, peer_ip, &dst.sin_addr);
        int sent = sendto(sock_, reinterpret_cast<const char*>(frame), static_cast<int>(len), 0,
                          reinterpret_cast<sockaddr*>(&dst), sizeof(dst));
        return sent == static_cast<int>(len);
    }

    size_t recv_frame(uint8_t* out_buf, size_t max_len) {
        if (sock_ == NIN_INVALID_SOCK || !out_buf || max_len == 0) return 0;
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


