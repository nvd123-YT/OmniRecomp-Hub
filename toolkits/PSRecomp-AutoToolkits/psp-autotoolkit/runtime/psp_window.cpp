#include "psp_window.h"
#include <vector>
#include <cstring>
#include <cstdio>

#ifdef _WIN32
#include <windows.h>
#include <mmsystem.h>

static HWND g_hwnd = nullptr;
static bool g_quit = false;
static std::vector<uint32_t> g_rgba_buf(480 * 272, 0xFF000000u);

static LRESULT CALLBACK PspWndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_CLOSE || msg == WM_DESTROY) { g_quit = true; PostQuitMessage(0); return 0; }
    return DefWindowProcA(hwnd, msg, wp, lp);
}

void PspHostPlatform::init_window(const char* title, bool enable_gui) {
    headless = !enable_gui;
    if (headless) return;
    WNDCLASSA wc{}; wc.lpfnWndProc = PspWndProc; wc.hInstance = GetModuleHandleA(nullptr);
    wc.lpszClassName = "PSPRecompWindowClass"; wc.hCursor = LoadCursorA(nullptr, IDC_ARROW);
    RegisterClassA(&wc);
    RECT rc{0, 0, 960, 544};
    AdjustWindowRect(&rc, WS_OVERLAPPEDWINDOW, FALSE);
    g_hwnd = CreateWindowA(wc.lpszClassName, title, WS_OVERLAPPEDWINDOW | WS_VISIBLE,
        CW_USEDEFAULT, CW_USEDEFAULT, rc.right - rc.left, rc.bottom - rc.top, nullptr, nullptr, wc.hInstance, nullptr);
}

bool PspHostPlatform::pump_messages() {
    if (headless || !g_hwnd) return !g_quit;
    MSG msg{};
    while (PeekMessageA(&msg, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    return !g_quit;
}

void PspHostPlatform::present_vram(const uint8_t* vram, uint32_t vram_size) {
    if (headless || !g_hwnd || !vram) return;
    uint32_t off = (fb_addr & 0x3FFFFFFFu) >= 0x04000000u ? ((fb_addr & 0x3FFFFFFFu) - 0x04000000u) : 0;
    for (int y = 0; y < 272; ++y) {
        for (int x = 0; x < 480; ++x) {
            uint32_t idx = (uint32_t)(y * fb_stride + x);
            uint32_t c = 0xFF000000u;
            if (fb_pixel_format == 3 && off + idx * 4 + 4 <= vram_size) {
                uint32_t p; std::memcpy(&p, vram + off + idx * 4, 4);
                c = 0xFF000000u | ((p & 0xFFu) << 16) | (p & 0xFF00u) | ((p >> 16) & 0xFFu);
            } else if (fb_pixel_format == 0 && off + idx * 2 + 2 <= vram_size) {
                uint16_t p; std::memcpy(&p, vram + off + idx * 2, 2);
                uint32_t r = ((p & 0x1Fu) * 255u) / 31u, g = (((p >> 5) & 0x3Fu) * 255u) / 63u, b = (((p >> 11) & 0x1Fu) * 255u) / 31u;
                c = 0xFF000000u | (r << 16) | (g << 8) | b;
            }
            g_rgba_buf[y * 480 + x] = c;
        }
    }
    HDC hdc = GetDC(g_hwnd);
    BITMAPINFO bmi{}; bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = 480; bmi.bmiHeader.biHeight = -272; bmi.bmiHeader.biPlanes = 1; bmi.bmiHeader.biBitCount = 32;
    RECT cr{}; GetClientRect(g_hwnd, &cr);
    StretchDIBits(hdc, 0, 0, cr.right, cr.bottom, 0, 0, 480, 272, g_rgba_buf.data(), &bmi, DIB_RGB_COLORS, SRCCOPY);
    ReleaseDC(g_hwnd, hdc);
}

struct XInputGamepad { uint16_t wButtons; uint8_t bLeftTrigger, bRightTrigger; int16_t sThumbLX, sThumbLY, sThumbRX, sThumbRY; };
struct XInputState { uint32_t dwPacketNumber; XInputGamepad Gamepad; };
using PfnXInputGetState = uint32_t (WINAPI*)(uint32_t, XInputState*);

PspPadState PspHostPlatform::poll_controller() {
    PspPadState out{};
    // 1. PlayStation DualShock 3 / DualShock 4 / DualSense / USB & Bluetooth HID Gamepad (joyGetPosEx)
    JOYINFOEX ji{}; ji.dwSize = sizeof(JOYINFOEX); ji.dwFlags = JOY_RETURNALL;
    if (joyGetPosEx(JOYSTICKID1, &ji) == JOYERR_NOERROR) {
        out.lx = (uint8_t)(ji.dwXpos >> 8);
        out.ly = (uint8_t)(ji.dwYpos >> 8);
        // DualShock 4 / DualSense standard Windows HID button bit layout:
        // Bit 0=Square, 1=Cross, 2=Circle, 3=Triangle, 4=L1, 5=R1, 8=Create/Share(Select), 9=Options(Start), 12=PS
        if (ji.dwButtons & (1u << 0)) out.buttons |= PSP_CTRL_SQUARE;
        if (ji.dwButtons & (1u << 1)) out.buttons |= PSP_CTRL_CROSS;
        if (ji.dwButtons & (1u << 2)) out.buttons |= PSP_CTRL_CIRCLE;
        if (ji.dwButtons & (1u << 3)) out.buttons |= PSP_CTRL_TRIANGLE;
        if (ji.dwButtons & (1u << 4)) out.buttons |= PSP_CTRL_LTRIGGER;
        if (ji.dwButtons & (1u << 5)) out.buttons |= PSP_CTRL_RTRIGGER;
        if (ji.dwButtons & (1u << 8)) out.buttons |= PSP_CTRL_SELECT;
        if (ji.dwButtons & (1u << 9)) out.buttons |= PSP_CTRL_START;
        if (ji.dwButtons & (1u << 12)) out.buttons |= PSP_CTRL_HOME;
        if (ji.dwPOV != JOY_POVCENTERED) {
            if (ji.dwPOV >= 31500 || ji.dwPOV <= 4500) out.buttons |= PSP_CTRL_UP;
            if (ji.dwPOV >= 4500 && ji.dwPOV <= 13500) out.buttons |= PSP_CTRL_RIGHT;
            if (ji.dwPOV >= 13500 && ji.dwPOV <= 22500) out.buttons |= PSP_CTRL_DOWN;
            if (ji.dwPOV >= 22500 && ji.dwPOV <= 31500) out.buttons |= PSP_CTRL_LEFT;
        }
    }
    // 2. XInput Gamepad (Xbox / DS4Windows / Steam Input)
    static PfnXInputGetState pXInput = []() -> PfnXInputGetState {
        HMODULE m = LoadLibraryA("xinput1_4.dll");
        if (!m) m = LoadLibraryA("xinput9_1_0.dll");
        return m ? reinterpret_cast<PfnXInputGetState>(GetProcAddress(m, "XInputGetState")) : nullptr;
    }();
    XInputState xs{};
    if (pXInput && pXInput(0, &xs) == 0) {
        uint16_t b = xs.Gamepad.wButtons;
        if (b & 0x0001) out.buttons |= PSP_CTRL_UP;
        if (b & 0x0002) out.buttons |= PSP_CTRL_DOWN;
        if (b & 0x0004) out.buttons |= PSP_CTRL_LEFT;
        if (b & 0x0008) out.buttons |= PSP_CTRL_RIGHT;
        if (b & 0x0010) out.buttons |= PSP_CTRL_START;
        if (b & 0x0020) out.buttons |= PSP_CTRL_SELECT;
        if (b & 0x0100) out.buttons |= PSP_CTRL_LTRIGGER;
        if (b & 0x0200) out.buttons |= PSP_CTRL_RTRIGGER;
        if (b & 0x1000) out.buttons |= PSP_CTRL_CROSS;
        if (b & 0x2000) out.buttons |= PSP_CTRL_CIRCLE;
        if (b & 0x4000) out.buttons |= PSP_CTRL_SQUARE;
        if (b & 0x8000) out.buttons |= PSP_CTRL_TRIANGLE;
        out.lx = (uint8_t)((xs.Gamepad.sThumbLX + 32768) >> 8);
        out.ly = (uint8_t)((32767 - xs.Gamepad.sThumbLY) >> 8);
    }
    // 3. Keyboard Fallback (Arrows/WASD + Z=Cross, X=Circle, A=Square, S=Triangle, Q=L, E=R, Enter=Start, Backspace=Select)
    if (GetAsyncKeyState(VK_UP) & 0x8000) out.buttons |= PSP_CTRL_UP;
    if (GetAsyncKeyState(VK_DOWN) & 0x8000) out.buttons |= PSP_CTRL_DOWN;
    if (GetAsyncKeyState(VK_LEFT) & 0x8000) out.buttons |= PSP_CTRL_LEFT;
    if (GetAsyncKeyState(VK_RIGHT) & 0x8000) out.buttons |= PSP_CTRL_RIGHT;
    if (GetAsyncKeyState('Z') & 0x8000) out.buttons |= PSP_CTRL_CROSS;
    if (GetAsyncKeyState('X') & 0x8000) out.buttons |= PSP_CTRL_CIRCLE;
    if (GetAsyncKeyState('A') & 0x8000) out.buttons |= PSP_CTRL_SQUARE;
    if (GetAsyncKeyState('S') & 0x8000) out.buttons |= PSP_CTRL_TRIANGLE;
    if (GetAsyncKeyState('Q') & 0x8000) out.buttons |= PSP_CTRL_LTRIGGER;
    if (GetAsyncKeyState('E') & 0x8000) out.buttons |= PSP_CTRL_RTRIGGER;
    if (GetAsyncKeyState(VK_RETURN) & 0x8000) out.buttons |= PSP_CTRL_START;
    if (GetAsyncKeyState(VK_BACK) & 0x8000) out.buttons |= PSP_CTRL_SELECT;
    return out;
}

static HWAVEOUT g_hwo = nullptr;
void PspHostPlatform::play_audio_pcm16(const int16_t* samples, int sample_count, int channels) {
    if (headless || !samples || sample_count <= 0) return;
    if (!g_hwo) {
        WAVEFORMATEX wf{}; wf.wFormatTag = WAVE_FORMAT_PCM; wf.nChannels = (WORD)channels;
        wf.nSamplesPerSec = 44100; wf.wBitsPerSample = 16;
        wf.nBlockAlign = (WORD)(channels * 2); wf.nAvgBytesPerSec = 44100 * wf.nBlockAlign;
        waveOutOpen(&g_hwo, WAVE_MAPPER, &wf, 0, 0, CALLBACK_NULL);
    }
    if (g_hwo) {
        WAVEHDR hdr{}; hdr.lpData = (LPSTR)samples; hdr.dwBufferLength = (DWORD)(sample_count * channels * 2);
        waveOutPrepareHeader(g_hwo, &hdr, sizeof(WAVEHDR));
        waveOutWrite(g_hwo, &hdr, sizeof(WAVEHDR));
    }
}

void PspHostPlatform::shutdown() {
    if (g_hwo) { waveOutClose(g_hwo); g_hwo = nullptr; }
    if (g_hwnd) { DestroyWindow(g_hwnd); g_hwnd = nullptr; }
}

#else
#include <SDL.h>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <vector>

static SDL_Window* g_psp_window = nullptr;
static SDL_Renderer* g_psp_renderer = nullptr;
static SDL_Texture* g_psp_texture = nullptr;
static SDL_GameController* g_psp_controller = nullptr;
static SDL_AudioDeviceID g_psp_audio_device = 0;
static bool g_quit = false;
static std::vector<uint32_t> g_rgba_buf(480 * 272, 0xFF000000u);

void PspHostPlatform::init_window(const char* title, bool enable_gui) {
    headless = !enable_gui;
    if (SDL_WasInit(0) == 0) {
        if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK) != 0) {
            std::fprintf(stderr, "[PSP host] SDL_Init failed: %s\\n", SDL_GetError());
            headless = true;
            return;
        }
    } else {
        (void)SDL_InitSubSystem(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK);
    }

    if (!headless) {
        g_psp_window = SDL_CreateWindow(
            title ? title : "PSP Recompilation",
            SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 960, 544,
            SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI);
        if (!g_psp_window) {
            std::fprintf(stderr, "[PSP host] SDL_CreateWindow failed: %s\\n", SDL_GetError());
            headless = true;
        } else {
            g_psp_renderer = SDL_CreateRenderer(g_psp_window, nullptr,
                SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);
            if (!g_psp_renderer) g_psp_renderer = SDL_CreateRenderer(g_psp_window, nullptr, SDL_RENDERER_SOFTWARE);
            if (!g_psp_renderer) {
                std::fprintf(stderr, "[PSP host] SDL_CreateRenderer failed: %s\\n", SDL_GetError());
                SDL_DestroyWindow(g_psp_window);
                g_psp_window = nullptr;
                headless = true;
            } else {
                g_psp_texture = SDL_CreateTexture(g_psp_renderer, SDL_PIXELFORMAT_ARGB8888,
                    SDL_TEXTUREACCESS_STREAMING, 480, 272);
                if (!g_psp_texture) {
                    std::fprintf(stderr, "[PSP host] SDL_CreateTexture failed: %s\\n", SDL_GetError());
                    SDL_DestroyRenderer(g_psp_renderer);
                    SDL_DestroyWindow(g_psp_window);
                    g_psp_renderer = nullptr;
                    g_psp_window = nullptr;
                    headless = true;
                }
            }
        }
    }

    SDL_AudioSpec wanted{};
    wanted.freq = 44100;
    wanted.format = AUDIO_S16SYS;
    wanted.channels = 2;
    wanted.samples = 1024;
    g_psp_audio_device = SDL_OpenAudioDevice(nullptr, 0, &wanted, nullptr, 0);
    if (g_psp_audio_device) SDL_PauseAudioDevice(g_psp_audio_device, 0);
    else std::fprintf(stderr, "[PSP host] SDL audio unavailable: %s\\n", SDL_GetError());
}

bool PspHostPlatform::pump_messages() {
    if (headless || !g_psp_window) return !g_quit;
    SDL_Event event;
    while (SDL_PollEvent(&event)) {
        if (event.type == SDL_QUIT ||
            (event.type == SDL_WINDOWEVENT && event.window.event == SDL_WINDOWEVENT_CLOSE)) {
            g_quit = true;
        }
    }
    return !g_quit;
}

void PspHostPlatform::present_vram(const uint8_t* vram, uint32_t vram_size) {
    if (headless || !g_psp_renderer || !g_psp_texture || !vram) return;
    const uint32_t off = (fb_addr & 0x3FFFFFFFu) >= 0x04000000u
        ? ((fb_addr & 0x3FFFFFFFu) - 0x04000000u) : 0;
    for (int y = 0; y < 272; ++y) {
        for (int x = 0; x < 480; ++x) {
            const uint32_t idx = static_cast<uint32_t>(y * fb_stride + x);
            uint32_t c = 0xFF000000u;
            if (fb_pixel_format == 3 && off + idx * 4 + 4 <= vram_size) {
                uint32_t pixel;
                std::memcpy(&pixel, vram + off + idx * 4, 4);
                c = 0xFF000000u | ((pixel & 0xFFu) << 16) | (pixel & 0xFF00u) | ((pixel >> 16) & 0xFFu);
            } else if (fb_pixel_format == 0 && off + idx * 2 + 2 <= vram_size) {
                uint16_t pixel;
                std::memcpy(&pixel, vram + off + idx * 2, 2);
                const uint32_t r = ((pixel & 0x1Fu) * 255u) / 31u;
                const uint32_t g = (((pixel >> 5) & 0x3Fu) * 255u) / 63u;
                const uint32_t b = (((pixel >> 11) & 0x1Fu) * 255u) / 31u;
                c = 0xFF000000u | (r << 16) | (g << 8) | b;
            }
            g_rgba_buf[static_cast<size_t>(y * 480 + x)] = c;
        }
    }
    SDL_UpdateTexture(g_psp_texture, nullptr, g_rgba_buf.data(), 480 * static_cast<int>(sizeof(uint32_t)));
    SDL_SetRenderDrawColor(g_psp_renderer, 0, 0, 0, 255);
    SDL_RenderClear(g_psp_renderer);
    SDL_RenderCopy(g_psp_renderer, g_psp_texture, nullptr, nullptr);
    SDL_RenderPresent(g_psp_renderer);
}

PspPadState PspHostPlatform::poll_controller() {
    PspPadState out{};
    if (!g_psp_controller || !SDL_GameControllerGetAttached(g_psp_controller)) {
        if (g_psp_controller) SDL_GameControllerClose(g_psp_controller);
        g_psp_controller = nullptr;
        for (int i = 0; i < SDL_NumJoysticks(); ++i) {
            if (SDL_IsGameController(i)) {
                g_psp_controller = SDL_GameControllerOpen(i);
                if (g_psp_controller) break;
            }
        }
    }
    SDL_GameControllerUpdate();
    if (g_psp_controller) {
        const auto down = [](SDL_GameControllerButton button) {
            return SDL_GameControllerGetButton(g_psp_controller, button) != 0;
        };
        if (down(SDL_CONTROLLER_BUTTON_DPAD_UP)) out.buttons |= PSP_CTRL_UP;
        if (down(SDL_CONTROLLER_BUTTON_DPAD_DOWN)) out.buttons |= PSP_CTRL_DOWN;
        if (down(SDL_CONTROLLER_BUTTON_DPAD_LEFT)) out.buttons |= PSP_CTRL_LEFT;
        if (down(SDL_CONTROLLER_BUTTON_DPAD_RIGHT)) out.buttons |= PSP_CTRL_RIGHT;
        if (down(SDL_CONTROLLER_BUTTON_A)) out.buttons |= PSP_CTRL_CROSS;
        if (down(SDL_CONTROLLER_BUTTON_B)) out.buttons |= PSP_CTRL_CIRCLE;
        if (down(SDL_CONTROLLER_BUTTON_X)) out.buttons |= PSP_CTRL_SQUARE;
        if (down(SDL_CONTROLLER_BUTTON_Y)) out.buttons |= PSP_CTRL_TRIANGLE;
        if (down(SDL_CONTROLLER_BUTTON_LEFTSHOULDER)) out.buttons |= PSP_CTRL_LTRIGGER;
        if (down(SDL_CONTROLLER_BUTTON_RIGHTSHOULDER)) out.buttons |= PSP_CTRL_RTRIGGER;
        if (down(SDL_CONTROLLER_BUTTON_START)) out.buttons |= PSP_CTRL_START;
        if (down(SDL_CONTROLLER_BUTTON_BACK)) out.buttons |= PSP_CTRL_SELECT;
        if (down(SDL_CONTROLLER_BUTTON_GUIDE)) out.buttons |= PSP_CTRL_HOME;
        out.lx = static_cast<uint8_t>((static_cast<int>(SDL_GameControllerGetAxis(g_psp_controller, SDL_CONTROLLER_AXIS_LEFTX)) + 32768) >> 8);
        out.ly = static_cast<uint8_t>((32767 - static_cast<int>(SDL_GameControllerGetAxis(g_psp_controller, SDL_CONTROLLER_AXIS_LEFTY))) >> 8);
    }

    const Uint8* keys = SDL_GetKeyboardState(nullptr);
    if (keys[SDL_SCANCODE_UP]) out.buttons |= PSP_CTRL_UP;
    if (keys[SDL_SCANCODE_DOWN]) out.buttons |= PSP_CTRL_DOWN;
    if (keys[SDL_SCANCODE_LEFT]) out.buttons |= PSP_CTRL_LEFT;
    if (keys[SDL_SCANCODE_RIGHT]) out.buttons |= PSP_CTRL_RIGHT;
    if (keys[SDL_SCANCODE_Z]) out.buttons |= PSP_CTRL_CROSS;
    if (keys[SDL_SCANCODE_X]) out.buttons |= PSP_CTRL_CIRCLE;
    if (keys[SDL_SCANCODE_C]) out.buttons |= PSP_CTRL_SQUARE;
    if (keys[SDL_SCANCODE_V]) out.buttons |= PSP_CTRL_TRIANGLE;
    if (keys[SDL_SCANCODE_Q]) out.buttons |= PSP_CTRL_LTRIGGER;
    if (keys[SDL_SCANCODE_E]) out.buttons |= PSP_CTRL_RTRIGGER;
    if (keys[SDL_SCANCODE_RETURN]) out.buttons |= PSP_CTRL_START;
    if (keys[SDL_SCANCODE_BACKSPACE]) out.buttons |= PSP_CTRL_SELECT;

    // WASD is the analog stick; arrow keys remain the independent D-pad.
    int analog_x = 0, analog_y = 0;
    if (keys[SDL_SCANCODE_A]) analog_x = -32768;
    else if (keys[SDL_SCANCODE_D]) analog_x = 32767;
    if (keys[SDL_SCANCODE_W]) analog_y = -32768;
    else if (keys[SDL_SCANCODE_S]) analog_y = 32767;
    out.lx = analog_x == 0 ? 128u : static_cast<uint8_t>((analog_x + 32768) >> 8);
    out.ly = analog_y == 0 ? 128u : static_cast<uint8_t>((32767 - analog_y) >> 8);
    return out;
}

void PspHostPlatform::play_audio_pcm16(const int16_t* samples, int sample_count, int channels) {
    if (headless || !samples || sample_count <= 0 || !g_psp_audio_device) return;
    const uint32_t bytes = static_cast<uint32_t>(sample_count * channels * static_cast<int>(sizeof(int16_t)));
    if (SDL_GetQueuedAudioSize(g_psp_audio_device) > 352800u) SDL_ClearQueuedAudio(g_psp_audio_device);
    if (SDL_QueueAudio(g_psp_audio_device, samples, bytes) != 0)
        std::fprintf(stderr, "[PSP host] audio queue failed: %s\\n", SDL_GetError());
}

void PspHostPlatform::shutdown() {
    if (g_psp_audio_device) {
        SDL_ClearQueuedAudio(g_psp_audio_device);
        SDL_CloseAudioDevice(g_psp_audio_device);
        g_psp_audio_device = 0;
    }
    if (g_psp_controller) { SDL_GameControllerClose(g_psp_controller); g_psp_controller = nullptr; }
    if (g_psp_texture) { SDL_DestroyTexture(g_psp_texture); g_psp_texture = nullptr; }
    if (g_psp_renderer) { SDL_DestroyRenderer(g_psp_renderer); g_psp_renderer = nullptr; }
    if (g_psp_window) { SDL_DestroyWindow(g_psp_window); g_psp_window = nullptr; }
}
#endif
