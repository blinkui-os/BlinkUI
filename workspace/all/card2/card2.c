// BlinkUI: Tools > "Set up card 2" (PaperPlane RG28XX). start.sh mounts the second SD card read-only at
// CARD2_PATH and writes CARD2_STATE_PATH ("ready" = has our marker, "unmarked" = never written to).
// Setting up = remount rw, write the marker, add Roms/<every card 1 system folder> + Bios/.
// Nothing already on the card is changed or deleted. Saves, states and settings stay on card 1.

#include <stdio.h>
#include <string.h>
#include <dirent.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include <msettings.h>

#include "defines.h"
#include "api.h"
#include "utils.h"

#define MARKER_PATH CARD2_PATH "/.minui-card2"

static void sizeText(char* out, int len) {
	struct statvfs st;
	if (statvfs(CARD2_PATH, &st)!=0) { snprintf(out, len, "size unknown"); return; }
	double gb = 1024.0*1024.0*1024.0;
	snprintf(out, len, "%.1f GB card, %.1f GB free",
		(double)st.f_blocks*st.f_frsize/gb, (double)st.f_bavail*st.f_frsize/gb);
}

static SDL_Surface* screen;
// a full-screen message right now (the work below runs between frames)
static void show(char* msg) {
	GFX_clear(screen);
	GFX_blitMessage(font.large, msg, screen, &(SDL_Rect){0,0,screen->w,screen->h}); // not NULL: see minui.c "Empty folder"
	GFX_flip(screen);
}

// mirror card 1's system folders; returns how many were added. Shows progress as it goes.
static int addFolders(void) {
	int added = 0;
	mkdir(ROMS2_PATH, 0755);
	mkdir(CARD2_PATH "/Bios", 0755);
	DIR* dh = opendir(ROMS_PATH);
	if (!dh) return 0;
	struct dirent* dp;
	char path[MAX_PATH];
	char msg[128];
	int seen = 0;
	while ((dp = readdir(dh))!=NULL) {
		if (dp->d_name[0]=='.' || dp->d_type!=DT_DIR) continue;
		snprintf(path, sizeof(path), "%s/%s", ROMS2_PATH, dp->d_name);
		if (mkdir(path, 0755)==0) added += 1;
		seen += 1;
		if (seen%4==1) {
			snprintf(msg, sizeof(msg), "Setting up card 2...\n\nChecked %i systems, %i folders added", seen, added);
			show(msg);
		}
	}
	closedir(dh);
	show("Setting up card 2...\n\nSaving to the card");
	return added;
}

int main(int argc, char* argv[]) {
	PWR_setCPUSpeed(CPU_SPEED_MENU);
	screen = GFX_init(MODE_MAIN);
	PAD_init();
	PWR_init();
	InitSettings();

	char state[16] = "";
	if (exists(CARD2_STATE_PATH)) getFile(CARD2_STATE_PATH, state, sizeof(state));
	int ready = prefixMatch("ready", state);
	int unmarked = prefixMatch("unmarked", state);

	char size[64];
	sizeText(size, sizeof(size));
	char msg[512];
	int can_act = 1;
	if (ready) snprintf(msg, sizeof(msg), "Card 2 is set up.\n%s\n\nA adds folders for any new systems.", size);
	else if (unmarked) snprintf(msg, sizeof(msg), "Set up card 2?\n%s\n\nAdds a Roms folder for each system\nand a Bios folder. Nothing on the card\nis changed or deleted.", size);
	else { snprintf(msg, sizeof(msg), "No second card found.\n\nPut a FAT32 or exFAT card in slot 2\nand restart."); can_act = 0; }

	int quit = 0;
	int dirty = 1;
	int show_setting = 0;
	while (!quit) {
		PAD_poll();
		if (PAD_justPressed(BTN_B)) quit = 1;
		else if (can_act && PAD_justPressed(BTN_A)) {
			show(unmarked ? "Setting up card 2...\n\nPreparing the card" : "Checking card 2...");
			int ok = 1;
			if (unmarked) ok = system("mount -o remount,rw '" CARD2_PATH "'")==0;
			if (ok && unmarked) {
				FILE* f = fopen(MARKER_PATH, "w");
				if (f) { fputs("MinUI card 2: Roms here show up with card 1's\n", f); fclose(f); }
				else ok = 0;
			}
			if (ok) {
				int added = addFolders();
				sync();
				putFile(CARD2_STATE_PATH, "ready");
				sizeText(size, sizeof(size));
				if (added) snprintf(msg, sizeof(msg), "DONE: card 2 is ready\n\n%i system folder%s added\n%s\n\nGames in card 2's Roms folders\nshow up with card 1's.", added, added==1?"":"s", size);
				else snprintf(msg, sizeof(msg), "DONE: card 2 is ready\n\nAll system folders were already there\n%s", size);
				ready = 1; unmarked = 0;
			}
			else snprintf(msg, sizeof(msg), "FAILED: could not write to card 2\n\nIs it locked or read-only?\nNothing on it was changed.");
			can_act = 0;
			dirty = 1;
		}

		PWR_update(&dirty, &show_setting, NULL, NULL);
		if (dirty) {
			GFX_clear(screen);
			GFX_blitHardwareGroup(screen, show_setting);
			GFX_blitMessage(font.large, msg, screen, &(SDL_Rect){0,0,screen->w,screen->h}); // not NULL: see minui.c "Empty folder"
			if (show_setting) GFX_blitHardwareHints(screen, show_setting);
			if (can_act) GFX_blitButtonGroup((char*[]){ "B","CANCEL", "A",ready?"ADD":"SET UP", NULL }, 1, screen, 1);
			else GFX_blitButtonGroup((char*[]){ "B","BACK", NULL }, 1, screen, 1);
			GFX_flip(screen);
			dirty = 0;
		}
		else GFX_sync();
	}

	QuitSettings();
	PWR_quit();
	PAD_quit();
	GFX_quit();
	return EXIT_SUCCESS;
}
