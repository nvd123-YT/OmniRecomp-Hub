#pragma once
#include "sega_core.hpp"
#include <vector>
#include <string>

#if defined(__APPLE__) || defined(__linux__)
#include <SDL2/SDL.h>
#endif

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <xinput.h>
#include <setupapi.h>
#pragma comment(lib, "xinput.lib")
#pragma comment(lib, "setupapi.lib")

struct SegaHiddAttributes {
    ULONG Size;
    USHORT VendorID;
    USHORT ProductID;
    USHORT VersionNumber;
};

using SegaHidD_GetHidGuid_t = void(__stdcall*)(GUID*);
using SegaHidD_GetAttributes_t = BOOLEAN(__stdcall*)(HANDLE, SegaHiddAttributes*);
#endif

enum class SegaHardwarePad : uint8_t {
    None = 0,
    XInput_Fallback = 1,
    Sega_Genesis_6Button_USB = 2,
    Sega_Saturn_3D_Pad = 3,
    Dreamcast_Controller_Adapter = 4,
};

class SegaInputManager {
    std::array<SegaPadState, 4> pads_{};
    SegaHardwarePad active_hw_ = SegaHardwarePad::None;
#if defined(__APPLE__) || defined(__linux__)
    std::array<SDL_GameController*, 4> controllers_{};
    bool sdl_initialized_ = false;
#endif

    static float norm_axis(int16_t v, int16_t dz) {
        if (v > -dz && v < dz) return 0.0f;
        float f = static_cast<float>(v) / 32767.0f;
        return f < -1.0f ? -1.0f : (f > 1.0f ? 1.0f : f);
    }

public:
    ~SegaInputManager() {
#if defined(__APPLE__) || defined(__linux__)
        for (auto*& controller : controllers_) {
            if (controller) SDL_GameControllerClose(controller);
            controller = nullptr;
        }
#endif
    }

    bool detect_sega_usb_pad() {
#ifdef _WIN32
        HMODULE hid = LoadLibraryA("hid.dll");
        if (!hid) return false;
        auto get_guid = reinterpret_cast<SegaHidD_GetHidGuid_t>(GetProcAddress(hid, "HidD_GetHidGuid"));
        auto get_attr = reinterpret_cast<SegaHidD_GetAttributes_t>(GetProcAddress(hid, "HidD_GetAttributes"));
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

            HANDLE h = CreateFileA(detail->DevicePath, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
            if (h == INVALID_HANDLE_VALUE) continue;

            SegaHiddAttributes attr{};
            attr.Size = sizeof(SegaHiddAttributes);
            if (get_attr(h, &attr)) {
                // Sega (0x0CA3), Retro-Bit / 8BitDo Sega USB (0x2DC8 / 0x0079), Raphnet Dreamcast (0x289B)
                if (attr.VendorID == 0x0CA3 || attr.VendorID == 0x2DC8 || attr.VendorID == 0x289B) {
                    active_hw_ = (attr.VendorID == 0x289B) ? SegaHardwarePad::Dreamcast_Controller_Adapter : SegaHardwarePad::Sega_Saturn_3D_Pad;
                    CloseHandle(h);
                    SetupDiDestroyDeviceInfoList(info);
                    return true;
                }
            }
            CloseHandle(h);
        }
        SetupDiDestroyDeviceInfoList(info);
#endif
#if defined(__APPLE__) || defined(__linux__)
        if (!sdl_initialized_) {
            if (SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK) != 0) return false;
            sdl_initialized_ = true;
        }
        SDL_GameControllerUpdate();
        if (controllers_[0] && SDL_GameControllerGetAttached(controllers_[0])) return true;
        for (int i = 0; i < SDL_NumJoysticks(); ++i) {
            if (!SDL_IsGameController(i)) continue;
            SDL_GameController* candidate = SDL_GameControllerOpen(i);
            if (!candidate) continue;
            const char* name = SDL_GameControllerName(candidate);
            const std::string device = name ? name : "";
            if (device.find("Sega") != std::string::npos ||
                device.find("Retro-Bit") != std::string::npos ||
                device.find("Saturn") != std::string::npos ||
                device.find("Dreamcast") != std::string::npos ||
                device.find("Raphnet") != std::string::npos) {
                controllers_[0] = candidate;
                active_hw_ = (device.find("Dreamcast") != std::string::npos ||
                              device.find("Raphnet") != std::string::npos)
                    ? SegaHardwarePad::Dreamcast_Controller_Adapter
                    : SegaHardwarePad::Sega_Saturn_3D_Pad;
                return true;
            }
            SDL_GameControllerClose(candidate);
        }
        // Generic SDL game controllers (Xbox pads, DualSense, etc.) are a
        // portable fallback even when the vendor-specific Sega VID is absent.
        for (int i = 0; i < SDL_NumJoysticks(); ++i) {
            if (!SDL_IsGameController(i)) continue;
            SDL_GameController* candidate = SDL_GameControllerOpen(i);
            if (!candidate) continue;
            controllers_[0] = candidate;
            if (active_hw_ == SegaHardwarePad::None)
                active_hw_ = SegaHardwarePad::XInput_Fallback;
            return true;
        }
#endif
        return false;
    }

    void poll_all() {
        detect_sega_usb_pad();
#ifdef _WIN32
        for (DWORD i = 0; i < 4; ++i) {
            XINPUT_STATE xs{};
            if (XInputGetState(i, &xs) == ERROR_SUCCESS) {
                auto& p = pads_[i];
                p.connected = true;
                if (active_hw_ == SegaHardwarePad::None) active_hw_ = SegaHardwarePad::XInput_Fallback;
                uint32_t b = 0;
                WORD w = xs.Gamepad.wButtons;
                // 6-Button Sega layout mapping: A=X, B=A, C=B, X=LB, Y=Y, Z=RB, L=LT, R=RT
                if (w & XINPUT_GAMEPAD_X) b |= (1u << 0);
                if (w & XINPUT_GAMEPAD_A) b |= (1u << 1);
                if (w & XINPUT_GAMEPAD_B) b |= (1u << 2);
                if (w & XINPUT_GAMEPAD_LEFT_SHOULDER) b |= (1u << 3);
                if (w & XINPUT_GAMEPAD_Y) b |= (1u << 4);
                if (w & XINPUT_GAMEPAD_RIGHT_SHOULDER) b |= (1u << 5);
                if (xs.Gamepad.bLeftTrigger > 40) b |= (1u << 6);
                if (xs.Gamepad.bRightTrigger > 40) b |= (1u << 7);
                if (w & XINPUT_GAMEPAD_START) b |= (1u << 8);
                if (w & XINPUT_GAMEPAD_BACK) b |= (1u << 9);
                if (w & XINPUT_GAMEPAD_DPAD_UP) b |= (1u << 10);
                if (w & XINPUT_GAMEPAD_DPAD_DOWN) b |= (1u << 11);
                if (w & XINPUT_GAMEPAD_DPAD_LEFT) b |= (1u << 12);
                if (w & XINPUT_GAMEPAD_DPAD_RIGHT) b |= (1u << 13);
                p.buttons = b;
                p.lx = norm_axis(xs.Gamepad.sThumbLX, XINPUT_GAMEPAD_LEFT_THUMB_DEADZONE);
                p.ly = norm_axis(xs.Gamepad.sThumbLY, XINPUT_GAMEPAD_LEFT_THUMB_DEADZONE);
                p.analog_l = static_cast<float>(xs.Gamepad.bLeftTrigger) / 255.0f;
                p.analog_r = static_cast<float>(xs.Gamepad.bRightTrigger) / 255.0f;
                XINPUT_VIBRATION vib{static_cast<WORD>(p.purupuru_rumble * 257), static_cast<WORD>(p.purupuru_rumble * 257)};
                XInputSetState(i, &vib);
            } else {
                pads_[i].connected = false;
            }
        }
#elif defined(__APPLE__) || defined(__linux__)
        if (!sdl_initialized_) return;
        SDL_GameControllerUpdate();
        for (int i = 0; i < 4; ++i) {
            auto*& controller = controllers_[static_cast<size_t>(i)];
            if (controller && !SDL_GameControllerGetAttached(controller)) {
                SDL_GameControllerClose(controller);
                controller = nullptr;
                pads_[static_cast<size_t>(i)].connected = false;
            }
            if (!controller && i == 0) {
                for (int index = 0; index < SDL_NumJoysticks(); ++index) {
                    if (SDL_IsGameController(index)) {
                        controller = SDL_GameControllerOpen(index);
                        if (controller) break;
                    }
                }
            }
            auto& p = pads_[static_cast<size_t>(i)];
            if (!controller) { p.connected = false; continue; }
            p.connected = true;
            const auto down = [controller](SDL_GameControllerButton button) {
                return SDL_GameControllerGetButton(controller, button) != 0;
            };
            uint32_t b = 0;
            // Preserve the Sega six-button order rather than Xbox's face-button labels.
            if (down(SDL_CONTROLLER_BUTTON_X)) b |= (1u << 0); // A
            if (down(SDL_CONTROLLER_BUTTON_A)) b |= (1u << 1); // B
            if (down(SDL_CONTROLLER_BUTTON_B)) b |= (1u << 2); // C
            if (down(SDL_CONTROLLER_BUTTON_LEFTSHOULDER)) b |= (1u << 3); // X
            if (down(SDL_CONTROLLER_BUTTON_Y)) b |= (1u << 4); // Y
            if (down(SDL_CONTROLLER_BUTTON_RIGHTSHOULDER)) b |= (1u << 5); // Z
            if (down(SDL_CONTROLLER_BUTTON_START)) b |= (1u << 8);
            if (down(SDL_CONTROLLER_BUTTON_BACK)) b |= (1u << 9);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_UP)) b |= (1u << 10);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_DOWN)) b |= (1u << 11);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_LEFT)) b |= (1u << 12);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_RIGHT)) b |= (1u << 13);
            p.buttons = b;
            p.lx = norm_axis(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTX), 7849);
            p.ly = norm_axis(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTY), 7849);
            const int lt = SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERLEFT);
            const int rt = SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERRIGHT);
            p.analog_l = static_cast<float>(lt > 0 ? lt : 0) / 32767.0f;
            p.analog_r = static_cast<float>(rt > 0 ? rt : 0) / 32767.0f;
            (void)SDL_GameControllerRumble(controller,
                static_cast<Uint16>(p.purupuru_rumble * 257u),
                static_cast<Uint16>(p.purupuru_rumble * 257u), 100);
        }
#endif
    }

    SegaPadState& pad(size_t idx = 0) { return pads_[idx & 3]; }
};
