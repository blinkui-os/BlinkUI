// BlinkUI: Tools > "HDMI test" (PaperPlane RG28XX, docs/PLAN-paperplane-hdmi-strip.md step 1).
// Shows which screen this run draws on, the TV's mode, the ALSA cards and the sound route start.sh
// chose, and plays a 440 Hz tone (A plays it again). Every run appends what it saw to
// $LOGS_PATH/pp-start.txt, so the TV session's results can be read off the card afterwards.

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <unistd.h>
#include <msettings.h>

#include "defines.h"
#include "api.h"
#include "utils.h"

#define DRM "/sys/class/drm/card0-HDMI-A-1/"
#define TONE_RATE 48000
#define TONE_SECS 2

static void readLine(const char* path, char* out, int len) {
	out[0] = '\0';
	FILE* f = fopen(path, "r");
	if (!f) { snprintf(out, len, "?"); return; }
	if (fgets(out, len, f)) out[strcspn(out, "\n")] = '\0';
	fclose(f);
}

// " 0 [Codec ]: ..." lines of /proc/asound/cards -> "0:Codec 1:HDMI"
static void alsaCards(char* out, int len) {
	out[0] = '\0';
	FILE* f = fopen("/proc/asound/cards", "r");
	if (!f) { snprintf(out, len, "none"); return; }
	char line[256];
	while (fgets(line, sizeof(line), f)) {
		int n; char id[32];
		if (sscanf(line, " %d [%31[^] ]", &n, id)==2) {
			int l = strlen(out);
			snprintf(out+l, len-l, "%s%i:%s", l?" ":"", n, id);
		}
	}
	fclose(f);
	if (!out[0]) snprintf(out, len, "none");
}

static int tone_left = 0;
static void toneCallback(void* userdata, Uint8* stream, int len) {
	static unsigned phase = 0;
	int16_t* s = (int16_t*)stream;
	int frames = len / 4;
	for (int i=0; i<frames; i++) {
		int16_t v = 0;
		if (tone_left > 0) { v = (int16_t)(8000 * sinf(2.0f*(float)M_PI*440.0f*phase/TONE_RATE)); phase++; tone_left--; }
		s[i*2] = v; s[i*2+1] = v;
	}
}

int main(int argc, char* argv[]) {
	PWR_setCPUSpeed(CPU_SPEED_MENU);
	SDL_Surface* screen = GFX_init(MODE_MAIN);
	PAD_init();
	PWR_init();
	InitSettings();

	char status[32], enabled[32], mode[32], cards[128], dmode[48], audio[96];
	putFile(DRM "status", "detect");   // port is forced off on the kernel line: check the real cable
	readLine(DRM "status", status, sizeof(status));
	readLine(DRM "enabled", enabled, sizeof(enabled));
	readLine(DRM "modes", mode, sizeof(mode));   // first line = the TV's preferred mode
	if (!mode[0]) snprintf(mode, sizeof(mode), "none");
	alsaCards(cards, sizeof(cards));
	char* conn = getenv("SDL_KMSDRM_CONNECTOR");
	char* pcm = getenv("PP_ALSA_PCM");
	SDL_DisplayMode dm;
	if (SDL_GetCurrentDisplayMode(0, &dm)==0) snprintf(dmode, sizeof(dmode), "%ix%i@%i", dm.w, dm.h, dm.refresh_rate);
	else snprintf(dmode, sizeof(dmode), "? (%s)", SDL_GetError());

	SDL_InitSubSystem(SDL_INIT_AUDIO);
	SDL_AudioSpec want = {0}, have;
	want.freq = TONE_RATE; want.format = AUDIO_S16SYS; want.channels = 2; want.samples = 1024;
	want.callback = toneCallback;
	SDL_AudioDeviceID dev = SDL_OpenAudioDevice(NULL, 0, &want, &have, 0);
	if (dev) { snprintf(audio, sizeof(audio), "open OK %iHz", have.freq); tone_left = TONE_RATE*TONE_SECS; SDL_PauseAudioDevice(dev, 0); }
	else snprintf(audio, sizeof(audio), "FAILED: %.70s", SDL_GetError());

	char msg[768];
	snprintf(msg, sizeof(msg),
		"HDMI cable: %s (enabled: %s)\n"
		"Drawing on: %s\n"
		"Screen: %ix%i, display %s\n"
		"TV mode: %s\n"
		"ALSA cards: %s\n"
		"Sound to: %s\n"
		"Audio: %s\n\n"
		"A tone should play now: where do you hear it?",
		status, enabled, conn ? conn : "built-in screen", screen->w, screen->h, dmode, mode, cards,
		pcm ? pcm : "speaker (pp_mix)", audio);

	char* logs = getenv("LOGS_PATH");
	if (logs) {
		char path[MAX_PATH];
		snprintf(path, sizeof(path), "%s/pp-start.txt", logs);
		FILE* f = fopen(path, "a");
		if (f) {
			fprintf(f, "hdmitest: cable=%s enabled=%s conn=%s screen=%ix%i display=%s tvmode=%s alsa=[%s] pcm=%s audio=%s uptime=%u\n",
				status, enabled, conn ? conn : "-", screen->w, screen->h, dmode, mode, cards, pcm ? pcm : "-", audio, SDL_GetTicks());
			fclose(f);
		}
		sync();
	}

	int quit = 0, dirty = 1, show_setting = 0;
	while (!quit) {
		PAD_poll();
		if (PAD_justPressed(BTN_B)) quit = 1;
		else if (dev && PAD_justPressed(BTN_A)) {
			SDL_LockAudioDevice(dev); tone_left = TONE_RATE*TONE_SECS; SDL_UnlockAudioDevice(dev);
		}
		PWR_update(&dirty, &show_setting, NULL, NULL);
		if (dirty) {
			GFX_clear(screen);
			GFX_blitHardwareGroup(screen, show_setting);
			GFX_blitMessage(font.small, msg, screen, &(SDL_Rect){0,0,screen->w,screen->h}); // not NULL: see minui.c "Empty folder"
			if (show_setting) GFX_blitHardwareHints(screen, show_setting);
			GFX_blitButtonGroup((char*[]){ "B","BACK", "A","TONE", NULL }, 1, screen, 1);
			GFX_flip(screen);
			dirty = 0;
		}
		else GFX_sync();
	}

	if (dev) SDL_CloseAudioDevice(dev);
	QuitSettings();
	PWR_quit();
	PAD_quit();
	GFX_quit();
	return EXIT_SUCCESS;
}
