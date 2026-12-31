#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>
#include <string.h>
#include <fcntl.h>
#include <dirent.h>
#include <linux/input.h>
#include <pthread.h>

#include <msettings.h>

#include <sys/types.h>
#include <sys/stat.h>
#include <sys/ioctl.h>

// #include "defines.h"

#define VOLUME_MIN 		0
#define VOLUME_MAX 		20
#define BRIGHTNESS_MIN 	0
#define BRIGHTNESS_MAX 	10

// uses different codes from SDL
#define CODE_MENU		312 // but also 354
#define CODE_PLUS		115
#define CODE_MINUS		114

//	for ev.value
#define RELEASED	0
#define PRESSED		1
#define REPEAT		2

static int	input_fd = 0;
static struct input_event ev;

static pthread_t hdmi_pt;
#define HDMI_STATE_PATH "/sys/class/extcon/hdmi/cable.0/state"
// BlinkUI: on PaperPlane start.sh writes /tmp/pp_hdmi (1 = this program was started on the TV)
#define PP_HDMI_PATH "/tmp/pp_hdmi"
#define getHDMIState() (access(PP_HDMI_PATH, F_OK)==0 ? getInt(PP_HDMI_PATH) : getInt(HDMI_STATE_PATH))

int getInt(char* path) {
	int i = 0;
	FILE *file = fopen(path, "r");
	if (file!=NULL) {
		fscanf(file, "%i", &i);
		fclose(file);
	}
	return i;
}

// BlinkUI (PaperPlane): /tmp/pp_hdmi only says which screen this run started on; the live cable state is the
// DRM connector, which must be told to "detect" first (the kernel line forces the port off: video=HDMI-A-1:d).
// Watching it here lets a running game see the plug/unplug (minarch hdmimon: autosave + resume note, quit,
// start.sh starts minui again on the right screen and it resumes the game).
#define PP_DRM_HDMI "/sys/class/drm/card0-HDMI-A-1/status"
static int liveHDMIState(void) {
	if (access(PP_HDMI_PATH, F_OK)!=0) return getInt(HDMI_STATE_PATH);
	FILE* f = fopen(PP_DRM_HDMI, "w");
	if (f) { fputs("detect", f); fclose(f); }
	char st[16] = "";
	f = fopen(PP_DRM_HDMI, "r");
	if (!f) return getInt(PP_HDMI_PATH);
	if (!fgets(st, sizeof(st), f)) st[0] = '\0';
	fclose(f);
	return strncmp(st, "connected", 9)==0;
}

static void* watchHDMI(void *arg) {
	int has_hdmi,had_hdmi;
	
	has_hdmi = had_hdmi = getHDMIState();
	SetHDMI(has_hdmi);
	
	while(1) {
		sleep(1);
		
		has_hdmi = liveHDMIState();
		if (had_hdmi!=has_hdmi) {
			had_hdmi = has_hdmi;
			SetHDMI(has_hdmi);
		}
	}
	
	return 0;
}

int main (int argc, char *argv[]) {
	InitSettings();
	pthread_create(&hdmi_pt, NULL, &watchHDMI, NULL);
	
	// PaperPlaneOS (mainline kernel): menu is on the gamepad (event2, code 316), volume keys on event3
	int mainline = access("/sys/class/power_supply/axp20x-usb", F_OK)==0;
	int code_menu = mainline ? 316 : CODE_MENU;
	int keylog = getenv("PP_KEYLOG")!=NULL; // debug: log every key event to stdout
	int pad_fd = -1;
	if (mainline) {
		input_fd = open("/dev/input/event3", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
		pad_fd = open("/dev/input/event2", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
	}
	else input_fd = open("/dev/input/event1", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
	
	uint32_t input;
	uint32_t val;
	uint32_t menu_pressed = 0;
	
	uint32_t up_pressed = 0;
	uint32_t up_just_pressed = 0;
	uint32_t up_repeat_at = 0;
	
	uint32_t down_pressed = 0;
	uint32_t down_just_pressed = 0;
	uint32_t down_repeat_at = 0;
	
	uint8_t ignore;
	uint32_t then;
	uint32_t now;
	struct timeval tod;
	
	gettimeofday(&tod, NULL);
	then = tod.tv_sec * 1000 + tod.tv_usec / 1000; // essential SDL_GetTicks()
	ignore = 0;
	
	while (1) {
		gettimeofday(&tod, NULL);
		now = tod.tv_sec * 1000 + tod.tv_usec / 1000;
		// TODO: check if if necessary
		if (now-then>1000) ignore = 1; // ignore input that arrived during sleep
		
		for (int f=0; f<2; f++) {
		int fd = f ? pad_fd : input_fd;
		if (fd<0) continue;
		while(read(fd, &ev, sizeof(ev))==sizeof(ev)) {
			if (ignore) continue;
			val = ev.value;

			if (( ev.type != EV_KEY ) || ( val > REPEAT )) continue;
			if (keylog) { printf("key fd%i code=%i val=%i t=%lu.%06lu now=%u\n", f, ev.code, val, (unsigned long)ev.input_event_sec, (unsigned long)ev.input_event_usec, now); fflush(stdout); }
			// printf("code: %i (%i)\n", ev.code, val); fflush(stdout);
			if (ev.code==code_menu) { menu_pressed = val; continue; }
			switch (ev.code) {
				case CODE_PLUS:
					up_pressed = up_just_pressed = val;
					if (val) up_repeat_at = now + 300;
				break;
				case CODE_MINUS:
					down_pressed = down_just_pressed = val;
					if (val) down_repeat_at = now + 300;
				break;
				default:
				break;
			}
		}
		}
		
		if (ignore) {
			menu_pressed = 0;
			up_pressed = up_just_pressed = 0;
			down_pressed = down_just_pressed = 0;
			up_repeat_at = 0;
			down_repeat_at = 0;
		}
		
		if (up_just_pressed || (up_pressed && now>=up_repeat_at)) {
			if (menu_pressed) {
				// printf("brightness up\n"); fflush(stdout);
				val = GetBrightness();
				if (val<BRIGHTNESS_MAX) SetBrightness(++val);
			}
			else {
				// printf("volume up\n"); fflush(stdout);
				val = GetVolume();
				if (val<VOLUME_MAX) SetVolume(++val);
			}
			
			if (up_just_pressed) up_just_pressed = 0;
			else up_repeat_at += 100;
		}
		
		if (down_just_pressed || (down_pressed && now>=down_repeat_at)) {
			if (menu_pressed) {
				// printf("brightness down\n"); fflush(stdout);
				val = GetBrightness();
				if (val>BRIGHTNESS_MIN) SetBrightness(--val);
			}
			else {
				// printf("volume down\n"); fflush(stdout);
				val = GetVolume();
				if (val>VOLUME_MIN) SetVolume(--val);
			}
			
			if (down_just_pressed) down_just_pressed = 0;
			else down_repeat_at += 100;
		}
		
		then = now;
		ignore = 0;
		
		usleep(16666); // 60fps
	}
}
