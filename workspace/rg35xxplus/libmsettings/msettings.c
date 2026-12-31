#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <linux/fb.h>
#include <sys/ioctl.h>
#include <errno.h>
#include <sys/stat.h>
#include <dlfcn.h>
#include <string.h>

#include "msettings.h"

///////////////////////////////////////

#define SETTINGS_VERSION 2
typedef struct Settings {
	int version; // future proofing
	int brightness;
	int headphones;
	int speaker;
	int unused[2]; // for future use
	// NOTE: doesn't really need to be persisted but still needs to be shared
	int jack; 
	int hdmi; 
} Settings;
static Settings DefaultSettings = {
	.version = SETTINGS_VERSION,
	.brightness = 5, // was 2: too dim on a fresh RG28XX card (BlinkUI first start)
	.headphones = 4,
	.speaker = 8,
	.jack = 0,
	.hdmi = 0,
};
static Settings* settings;

#define SHM_KEY "/SharedSettings"
static char SettingsPath[256];
static int shm_fd = -1;
static int is_host = 0;
static int shm_size = sizeof(Settings);

#define JACK_STATE_PATH "/sys/module/snd_soc_sunxi_component_jack/parameters/jack_state" // TODO: doesn't change, always 0
#define HDMI_STATE_PATH "/sys/class/switch/hdmi/cable.0/state"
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

void InitSettings(void) {	
	sprintf(SettingsPath, "%s/msettings.bin", getenv("USERDATA_PATH"));
	
	shm_fd = shm_open(SHM_KEY, O_RDWR | O_CREAT | O_EXCL, 0644); // see if it exists
	if (shm_fd==-1 && errno==EEXIST) { // already exists
		puts("Settings client");
		shm_fd = shm_open(SHM_KEY, O_RDWR, 0644);
		settings = mmap(NULL, shm_size, PROT_READ | PROT_WRITE, MAP_SHARED, shm_fd, 0);
	}
	else { // host
		puts("Settings host"); // should always be keymon
		is_host = 1;
		// we created it so set initial size and populate
		ftruncate(shm_fd, shm_size);
		settings = mmap(NULL, shm_size, PROT_READ | PROT_WRITE, MAP_SHARED, shm_fd, 0);
		
		int fd = open(SettingsPath, O_RDONLY);
		if (fd>=0) {
			read(fd, settings, shm_size);
			// TODO: use settings->version for future proofing?
			close(fd);
		}
		else {
			// load defaults
			memcpy(settings, &DefaultSettings, shm_size);
		}
		
		// these shouldn't be persisted
		// settings->jack = 0;
		// settings->hdmi = 0;
	}
	
	int jack = getInt(JACK_STATE_PATH);
	int hdmi = getHDMIState();
	printf("brightness: %i (hdmi: %i)\nspeaker: %i (jack: %i)\n", settings->brightness, hdmi, settings->speaker, jack); fflush(stdout);
	
	// both of these set volume
	SetJack(jack);
	SetHDMI(hdmi);
	
	SetBrightness(GetBrightness());
	// system("echo $(< " BRIGHTNESS_PATH ")");
}
void QuitSettings(void) {
	munmap(settings, shm_size);
	if (is_host) shm_unlink(SHM_KEY);
}
static inline void SaveSettings(void) {
	int fd = open(SettingsPath, O_CREAT|O_WRONLY, 0644);
	if (fd>=0) {
		write(fd, settings, shm_size);
		close(fd);
		sync();
	}
}

int GetBrightness(void) { // 0-10
	return settings->brightness;
}
void SetBrightness(int value) {
	if (settings->hdmi) return;
	
	int raw;
	switch (value) {
		case  0: raw=  4; break;	//  0
		case  1: raw=  6; break;	//  2
		case  2: raw= 10; break;	//  4
		case  3: raw= 16; break;	//  6
		case  4: raw= 32; break;	// 16
		case  5: raw= 48; break;	// 16
		case  6: raw= 64; break;	// 16
		case  7: raw= 96; break;	// 32
		case  8: raw=128; break;	// 32
		case  9: raw=192; break;	// 64
		case 10: raw=255; break;	// 64
	}
	
	SetRawBrightness(raw);
	settings->brightness = value;
	SaveSettings();
}

int GetVolume(void) { // 0-20
	return settings->jack ? settings->headphones : settings->speaker;
}
void SetVolume(int value) {
	if (settings->hdmi) return;
	
	if (settings->jack) settings->headphones = value;
	else settings->speaker = value;
	
	int raw = value * 5;
	SetRawVolume(raw);
	SaveSettings();
}


// PaperPlaneOS / mainline: set ALSA simple controls "DAC", "Line Out" (and "Master" if any) via a dlopened libasound
static void MainlineVolume(int val) {
	static void* h = NULL;
	if (!h) h = dlopen("libasound.so.2", RTLD_NOW);
	if (!h) return;
	int (*mopen)(void**, int) = dlsym(h, "snd_mixer_open");
	int (*attach)(void*, const char*) = dlsym(h, "snd_mixer_attach");
	int (*reg)(void*, void*, void**) = dlsym(h, "snd_mixer_selem_register");
	int (*load)(void*) = dlsym(h, "snd_mixer_load");
	int (*mclose)(void*) = dlsym(h, "snd_mixer_close");
	void* (*first)(void*) = dlsym(h, "snd_mixer_first_elem");
	void* (*next)(void*) = dlsym(h, "snd_mixer_elem_next");
	const char* (*name)(void*) = dlsym(h, "snd_mixer_selem_get_name");
	int (*hasvol)(void*) = dlsym(h, "snd_mixer_selem_has_playback_volume");
	int (*range)(void*, long*, long*) = dlsym(h, "snd_mixer_selem_get_playback_volume_range");
	int (*setall)(void*, long) = dlsym(h, "snd_mixer_selem_set_playback_volume_all");
	int (*hassw)(void*) = dlsym(h, "snd_mixer_selem_has_playback_switch");
	int (*setsw)(void*, int) = dlsym(h, "snd_mixer_selem_set_playback_switch_all");
	if (!mopen||!attach||!reg||!load||!mclose||!first||!next||!name||!hasvol||!range||!setall||!hassw||!setsw) return;
	void* m = NULL;
	if (mopen(&m, 0)<0) return;
	if (attach(m, "default")<0 || reg(m, NULL, NULL)<0 || load(m)<0) { mclose(m); return; }
	for (void* e=first(m); e; e=next(e)) {
		// H616 codec (mainline): DAC -> Line Out -> speaker amp. DAC stays at max and on; the
		// DMA only runs once "DAC Playback Switch" and "Line Out Playback Switch" are on.
		const char* n = name(e);
		if (!n) continue;
		long lo=0, hi=0;
		if (!strcmp(n,"DAC")) {
			if (hassw(e)) setsw(e, 1);
			if (hasvol(e)) { range(e, &lo, &hi); setall(e, hi); }
		}
		else if (!strcmp(n,"Line Out") || !strcmp(n,"Master")) {
			if (hassw(e)) setsw(e, val>0);
			if (hasvol(e)) { range(e, &lo, &hi); setall(e, lo + (hi-lo)*val/100); }
		}
	}
	mclose(m);
}

#define DISP_LCD_SET_BRIGHTNESS  0x102
void SetRawBrightness(int val) { // 0 - 255
	if (settings->hdmi) return;
	
	printf("SetRawBrightness(%i)\n", val); fflush(stdout);
	if (access("/dev/disp", F_OK)!=0) { // PaperPlaneOS / mainline: sysfs backlight
		FILE* f = fopen("/sys/class/backlight/backlight/max_brightness", "r");
		int max = 0; if (f) { if (fscanf(f, "%i", &max)!=1) max = 0; fclose(f); }
		if (max<=0) max = 255;
		f = fopen("/sys/class/backlight/backlight/brightness", "w");
		if (f) { fprintf(f, "%i", (val*max+254)/255); fclose(f); }
		return;
	}
    int fd = open("/dev/disp", O_RDWR);
	if (fd>=0) {
	    unsigned long param[4]={0,val,0,0};
		ioctl(fd, DISP_LCD_SET_BRIGHTNESS, &param);
		close(fd);
	}
}
void SetRawVolume(int val) { // 0 - 100
	printf("SetRawVolume(%i)\n", val); fflush(stdout);
	if (access("/dev/disp", F_OK)!=0) { MainlineVolume(val); return; } // PaperPlaneOS: no amixer
	char cmd[256];
	sprintf(cmd, "amixer sset 'lineout volume' %i%% > /dev/null 2>&1", val);
	// // puts(cmd); fflush(stdout);
	system(cmd);
}

// monitored and set by thread in keymon
int GetJack(void) {
	return settings->jack;
}
void SetJack(int value) {
	// printf("SetJack(%i)\n", value); fflush(stdout);
	
	// char cmd[256];
	// sprintf(cmd, "amixer cset name='Playback Path' '%s' &> /dev/null", value?"HP":"SPK");
	// system(cmd);
	
	settings->jack = value;
	SetVolume(GetVolume());
}

int GetHDMI(void) {	
	// printf("GetHDMI() %i\n", settings->hdmi); fflush(stdout);
	return settings->hdmi;
}
void SetHDMI(int value) {
	// printf("SetHDMI(%i)\n", value); fflush(stdout);
	
	settings->hdmi = value;
	if (value) SetRawVolume(100); // max
	else SetVolume(GetVolume()); // restore
}

int GetMute(void) { return 0; }
void SetMute(int value) {}
