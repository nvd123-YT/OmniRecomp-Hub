#include "nintendo_input.hpp"
#include "nintendo_hid_controllers.hpp"
#include "sega_hid_controllers.hpp"
#include "xbox_input_impulse.hpp"
#include "psp_window.h"
#include "psp_audio_mixer.h"

int main() {
    NintendoInputManager nintendo;
    NintendoHidDriver nintendo_hid;
    SegaInputManager sega;
    XboxInputManager xbox;
    PspHostPlatform psp;
    PspAudioMixer psp_audio;

    // Exercise the host APIs without requiring physical controllers or a display.
    nintendo.poll_all();
    sega.poll_all();
    xbox.poll_all();
    (void)nintendo_hid.active_hardware();
    (void)psp.headless;
    (void)psp_audio.get_channel_rest_len(0);
    return 0;
}
