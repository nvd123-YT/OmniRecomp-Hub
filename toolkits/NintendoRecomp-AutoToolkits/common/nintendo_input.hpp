#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

#if defined(__APPLE__) || defined(__linux__)
#include <SDL2/SDL.h>
#endif

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <xinput.h>
#pragma comment(lib, "xinput.lib")
#endif

struct NintendoPadState {
    bool connected = false;
    uint32_t buttons = 0;
    float lx = 0.0f, ly = 0.0f;
    float cx = 0.0f, cy = 0.0f;
    float analog_l = 0.0f, analog_r = 0.0f;
    bool touch_down = false;
    float touch_x = 0.0f, touch_y = 0.0f;
    float pointer_x = 0.5f, pointer_y = 0.5f;
    float gyro[3]{0.0f, 0.0f, 0.0f};
    float accel[3]{0.0f, 0.0f, 0.0f};
    uint8_t rumble_low = 0;
    uint8_t rumble_high = 0;
};

class NintendoInputManager {
    std::array<NintendoPadState, 4> pads_{};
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
    ~NintendoInputManager() {
#if defined(__APPLE__) || defined(__linux__)
        for (auto*& controller : controllers_) {
            if (controller) SDL_GameControllerClose(controller);
            controller = nullptr;
        }
#endif
    }

    void poll_all() {
#ifdef _WIN32
        for (DWORD i = 0; i < 4; ++i) {
            XINPUT_STATE xs{};
            if (XInputGetState(i, &xs) == ERROR_SUCCESS) {
                auto& p = pads_[i];
                p.connected = true;
                uint32_t b = 0;
                WORD w = xs.Gamepad.wButtons;
                if (w & XINPUT_GAMEPAD_B) b |= (1u << 0);
                if (w & XINPUT_GAMEPAD_A) b |= (1u << 1);
                if (w & XINPUT_GAMEPAD_Y) b |= (1u << 2);
                if (w & XINPUT_GAMEPAD_X) b |= (1u << 3);
                if (w & XINPUT_GAMEPAD_LEFT_SHOULDER) b |= (1u << 4);
                if (w & XINPUT_GAMEPAD_RIGHT_SHOULDER) b |= (1u << 5);
                if (xs.Gamepad.bLeftTrigger > 40) b |= (1u << 6);
                if (xs.Gamepad.bRightTrigger > 40) b |= (1u << 7);
                if (w & XINPUT_GAMEPAD_BACK) b |= (1u << 8);
                if (w & XINPUT_GAMEPAD_START) b |= (1u << 9);
                if (w & XINPUT_GAMEPAD_LEFT_THUMB) b |= (1u << 10);
                if (w & XINPUT_GAMEPAD_RIGHT_THUMB) b |= (1u << 11);
                if (w & XINPUT_GAMEPAD_DPAD_UP) b |= (1u << 12);
                if (w & XINPUT_GAMEPAD_DPAD_DOWN) b |= (1u << 13);
                if (w & XINPUT_GAMEPAD_DPAD_LEFT) b |= (1u << 14);
                if (w & XINPUT_GAMEPAD_DPAD_RIGHT) b |= (1u << 15);
                p.buttons = b;
                p.lx = norm_axis(xs.Gamepad.sThumbLX, XINPUT_GAMEPAD_LEFT_THUMB_DEADZONE);
                p.ly = norm_axis(xs.Gamepad.sThumbLY, XINPUT_GAMEPAD_LEFT_THUMB_DEADZONE);
                p.cx = norm_axis(xs.Gamepad.sThumbRX, XINPUT_GAMEPAD_RIGHT_THUMB_DEADZONE);
                p.cy = norm_axis(xs.Gamepad.sThumbRY, XINPUT_GAMEPAD_RIGHT_THUMB_DEADZONE);
                p.analog_l = static_cast<float>(xs.Gamepad.bLeftTrigger) / 255.0f;
                p.analog_r = static_cast<float>(xs.Gamepad.bRightTrigger) / 255.0f;
                XINPUT_VIBRATION vib{static_cast<WORD>(p.rumble_low * 257), static_cast<WORD>(p.rumble_high * 257)};
                XInputSetState(i, &vib);
            } else {
                pads_[i].connected = false;
            }
        }
#elif defined(__APPLE__) || defined(__linux__)
        if (!sdl_initialized_) {
            if (SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK) != 0) return;
            sdl_initialized_ = true;
        }
        SDL_GameControllerUpdate();
        for (int i = 0; i < 4; ++i) {
            auto*& controller = controllers_[static_cast<size_t>(i)];
            if (controller && !SDL_GameControllerGetAttached(controller)) {
                SDL_GameControllerClose(controller);
                controller = nullptr;
                pads_[static_cast<size_t>(i)].connected = false;
            }
            if (!controller) {
                int count = SDL_NumJoysticks();
                for (int index = 0; index < count; ++index) {
                    if (!SDL_IsGameController(index)) continue;
                    bool already_open = false;
                    for (auto* other : controllers_) {
                        if (other && SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(other)) ==
                                     SDL_JoystickGetDeviceInstanceID(index)) {
                            already_open = true;
                            break;
                        }
                    }
                    if (already_open) continue;
                    controller = SDL_GameControllerOpen(index);
                    if (controller) break;
                }
            }
            auto& p = pads_[static_cast<size_t>(i)];
            if (!controller) { p.connected = false; continue; }
            p.connected = true;
            const auto down = [controller](SDL_GameControllerButton button) {
                return SDL_GameControllerGetButton(controller, button) != 0;
            };
            uint32_t b = 0;
            if (down(SDL_CONTROLLER_BUTTON_B)) b |= (1u << 0);
            if (down(SDL_CONTROLLER_BUTTON_A)) b |= (1u << 1);
            if (down(SDL_CONTROLLER_BUTTON_Y)) b |= (1u << 2);
            if (down(SDL_CONTROLLER_BUTTON_X)) b |= (1u << 3);
            if (down(SDL_CONTROLLER_BUTTON_LEFTSHOULDER)) b |= (1u << 4);
            if (down(SDL_CONTROLLER_BUTTON_RIGHTSHOULDER)) b |= (1u << 5);
            if (down(SDL_CONTROLLER_BUTTON_BACK)) b |= (1u << 8);
            if (down(SDL_CONTROLLER_BUTTON_START)) b |= (1u << 9);
            if (down(SDL_CONTROLLER_BUTTON_LEFTSTICK)) b |= (1u << 10);
            if (down(SDL_CONTROLLER_BUTTON_RIGHTSTICK)) b |= (1u << 11);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_UP)) b |= (1u << 12);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_DOWN)) b |= (1u << 13);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_LEFT)) b |= (1u << 14);
            if (down(SDL_CONTROLLER_BUTTON_DPAD_RIGHT)) b |= (1u << 15);
            p.buttons = b;
            p.lx = norm_axis(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTX), 7849);
            p.ly = norm_axis(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTY), 7849);
            p.cx = norm_axis(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_RIGHTX), 8689);
            p.cy = norm_axis(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_RIGHTY), 8689);
            const int lt = SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERLEFT);
            const int rt = SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERRIGHT);
            p.analog_l = static_cast<float>(lt > 0 ? lt : 0) / 32767.0f;
            p.analog_r = static_cast<float>(rt > 0 ? rt : 0) / 32767.0f;
            (void)SDL_GameControllerRumble(controller,
                static_cast<Uint16>(p.rumble_low * 257u),
                static_cast<Uint16>(p.rumble_high * 257u), 100);
        }
#endif
    }

    NintendoPadState& pad(size_t idx = 0) { return pads_[idx & 3]; }
};

