#pragma once
#include "nintendo_input.hpp"
#include <vector>
#include <string>

#ifdef _WIN32
#include <setupapi.h>
#pragma comment(lib, "setupapi.lib")
#else
#include <SDL2/SDL.h>
#endif

enum class NintendoHardwarePad : uint8_t {
    None = 0,
    Switch_Pro = 1,
    JoyCon_L = 2,
    JoyCon_R = 3,
    Switch2_Pro_Or_JoyCon2 = 4,
    GameCube_Adapter_4Port = 5,
};

class NintendoHidDriver {
#ifdef _WIN32
    HANDLE dev_ = INVALID_HANDLE_VALUE;
#else
    SDL_GameController* dev_ = nullptr;
    bool sdl_initialized_ = false;
#endif
    NintendoHardwarePad hw_type_ = NintendoHardwarePad::None;
    uint8_t pkt_counter_ = 0;

public:
    ~NintendoHidDriver() { close(); }

    void close() {
#ifdef _WIN32
        if (dev_ != INVALID_HANDLE_VALUE) {
            CloseHandle(dev_);
            dev_ = INVALID_HANDLE_VALUE;
        }
#else
        if (dev_) {
            SDL_GameControllerClose(dev_);
            dev_ = nullptr;
        }
#endif
    }

    bool open_first_nintendo_device() {
#ifdef _WIN32
        if (dev_ != INVALID_HANDLE_VALUE) return true;
        HMODULE hid = LoadLibraryA("hid.dll");
        if (!hid) return false;
        using GetGuid = void(__stdcall*)(GUID*);
        using GetAttributes = BOOLEAN(__stdcall*)(HANDLE, struct NinHiddAttributes*);
        struct NinHiddAttributes { ULONG Size; USHORT VendorID; USHORT ProductID; USHORT VersionNumber; };
        auto get_guid = reinterpret_cast<GetGuid>(GetProcAddress(hid, "HidD_GetHidGuid"));
        auto get_attr = reinterpret_cast<GetAttributes>(GetProcAddress(hid, "HidD_GetAttributes"));
        if (!get_guid || !get_attr) return false;
        GUID guid{};
        get_guid(&guid);
        HDEVINFO info = SetupDiGetClassDevsA(&guid, nullptr, nullptr, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
        if (info == INVALID_HANDLE_VALUE) return false;
        SP_DEVICE_INTERFACE_DATA if_data{};
        if_data.cbSize = sizeof(SP_DEVICE_INTERFACE_DATA);
        for (DWORD i = 0; SetupDiEnumDeviceInterfaces(info, nullptr, &guid, i, &if_data); ++i) {
            DWORD req = 0;
            SetupDiGetDeviceInterfaceDetailA(info, &if_data, nullptr, 0, &req, nullptr);
            if (req == 0) continue;
            std::vector<uint8_t> buf(req, 0);
            auto* detail = reinterpret_cast<SP_DEVICE_INTERFACE_DETAIL_DATA_A*>(buf.data());
            detail->cbSize = sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_A);
            if (!SetupDiGetDeviceInterfaceDetailA(info, &if_data, detail, req, nullptr, nullptr)) continue;
            HANDLE h = CreateFileA(detail->DevicePath, GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, nullptr);
            if (h == INVALID_HANDLE_VALUE) continue;
            NinHiddAttributes attr{};
            attr.Size = sizeof(NinHiddAttributes);
            if (get_attr(h, &attr) && attr.VendorID == 0x057E) {
                if (attr.ProductID == 0x2009) hw_type_ = NintendoHardwarePad::Switch_Pro;
                else if (attr.ProductID == 0x2006) hw_type_ = NintendoHardwarePad::JoyCon_L;
                else if (attr.ProductID == 0x2007) hw_type_ = NintendoHardwarePad::JoyCon_R;
                else if (attr.ProductID == 0x2066 || attr.ProductID == 0x2067 || attr.ProductID == 0x2069)
                    hw_type_ = NintendoHardwarePad::Switch2_Pro_Or_JoyCon2;
                else if (attr.ProductID == 0x0337) hw_type_ = NintendoHardwarePad::GameCube_Adapter_4Port;
                if (hw_type_ != NintendoHardwarePad::None) {
                    dev_ = h;
                    SetupDiDestroyDeviceInfoList(info);
                    return true;
                }
            }
            CloseHandle(h);
        }
        SetupDiDestroyDeviceInfoList(info);
        return false;
#else
        if (dev_ && SDL_GameControllerGetAttached(dev_)) return true;
        close();
        if (!sdl_initialized_) {
            if (SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK) != 0) return false;
            sdl_initialized_ = true;
        }
        SDL_GameControllerUpdate();
        for (int i = 0; i < SDL_NumJoysticks(); ++i) {
            if (!SDL_IsGameController(i)) continue;
            SDL_GameController* candidate = SDL_GameControllerOpen(i);
            if (!candidate) continue;
            const Uint16 vendor = SDL_GameControllerGetVendor(candidate);
            const char* raw_name = SDL_GameControllerName(candidate);
            const std::string name = raw_name ? raw_name : "";
            if (vendor == 0x057E || name.find("Nintendo") != std::string::npos ||
                name.find("Joy-Con") != std::string::npos || name.find("Switch Pro") != std::string::npos) {
                dev_ = candidate;
                if (name.find("Joy-Con (L)") != std::string::npos) hw_type_ = NintendoHardwarePad::JoyCon_L;
                else if (name.find("Joy-Con (R)") != std::string::npos) hw_type_ = NintendoHardwarePad::JoyCon_R;
                else if (name.find("GameCube") != std::string::npos) hw_type_ = NintendoHardwarePad::GameCube_Adapter_4Port;
                else if (name.find("2") != std::string::npos && name.find("Pro") != std::string::npos)
                    hw_type_ = NintendoHardwarePad::Switch2_Pro_Or_JoyCon2;
                else hw_type_ = NintendoHardwarePad::Switch_Pro;
                return true;
            }
            SDL_GameControllerClose(candidate);
        }
        return false;
#endif
    }

    // Sends the platform's supported rumble signal to the detected Nintendo pad.
    void send_hd_rumble(const NintendoPadState& pad) {
        if (!open_first_nintendo_device()) return;
#ifdef _WIN32
        OVERLAPPED ov{};
        DWORD written = 0;
        if (hw_type_ == NintendoHardwarePad::GameCube_Adapter_4Port) {
            uint8_t gc_rumble[5] = {0x11, static_cast<uint8_t>(pad.rumble_low > 20 ? 1 : 0), 0, 0, 0};
            WriteFile(dev_, gc_rumble, sizeof(gc_rumble), &written, &ov);
            return;
        }
        uint8_t report[49]{};
        report[0] = 0x10;
        report[1] = (pkt_counter_++) & 0x0F;
        if (pad.rumble_low == 0 && pad.rumble_high == 0) {
            report[2] = 0x00; report[3] = 0x01; report[4] = 0x40; report[5] = 0x40;
            report[6] = 0x00; report[7] = 0x01; report[8] = 0x40; report[9] = 0x40;
        } else {
            report[2] = 0x10; report[3] = static_cast<uint8_t>(pad.rumble_high >> 1);
            report[4] = 0x80; report[5] = static_cast<uint8_t>(pad.rumble_low >> 1);
            std::memcpy(&report[6], &report[2], 4);
        }
        WriteFile(dev_, report, sizeof(report), &written, &ov);
#else
        (void)SDL_GameControllerRumble(dev_,
            static_cast<Uint16>(pad.rumble_low * 257u),
            static_cast<Uint16>(pad.rumble_high * 257u), 150);
#endif
    }

    NintendoHardwarePad active_hardware() const { return hw_type_; }
};
