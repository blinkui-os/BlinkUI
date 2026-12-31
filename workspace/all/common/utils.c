#define _GNU_SOURCE // for strcasestr
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include <fcntl.h>
#include <math.h>
#include <ctype.h>
#include <sys/time.h>
#include "defines.h"
#include "utils.h"

///////////////////////////////////////

int prefixMatch(char* pre, char* str) {
	return (strncasecmp(pre,str,strlen(pre))==0);
}
int suffixMatch(char* suf, char* str) {
	int len = strlen(suf);
	int offset = strlen(str)-len;
	return (offset>=0 && strncasecmp(suf, str+offset, len)==0);
}
int exactMatch(char* str1, char* str2) {
	if (!str1 || !str2) return 0; // NULL isn't safe here
	int len1 = strlen(str1);
	if (len1!=strlen(str2)) return 0;
	return (strncmp(str1,str2,len1)==0);
}
int containsString(char* haystack, char* needle) {
	return strcasestr(haystack, needle) != NULL;
}
int hide(char* file_name) {
	return file_name[0]=='.' || suffixMatch(".disabled", file_name) || exactMatch("map.txt", file_name);
}

#ifdef PP_FOLDER_ALIASES
// Release plan step 3b: Roms folders named the way other firmwares do it (no "(TAG)") still work.
// alias (any case) -> pak tag + the name shown in the menu (regional name kept: genesis vs megadrive)
static const char* folder_aliases[][3] = {
	{"nes","FC","Nintendo NES"}, {"famicom","FC","Nintendo Famicom"}, {"fc","FC","Nintendo Famicom"},
	{"fds","FC","Nintendo Famicom Disk System"},
	{"snes","SFC","Nintendo SNES"}, {"sfc","SFC","Nintendo Super Famicom"}, {"superfamicom","SFC","Nintendo Super Famicom"},
	{"gb","GB","Nintendo Game Boy"}, {"gbc","GBC","Nintendo Game Boy Color"}, {"gba","GBA","Nintendo Game Boy Advance"},
	{"sgb","SGB","Nintendo Super Game Boy"}, {"vb","VB","Nintendo Virtual Boy"}, {"virtualboy","VB","Nintendo Virtual Boy"},
	{"pokemini","PKM","Nintendo Pokemon Mini"}, {"n64","N64","Nintendo 64"},
	{"sg1000","SMS","Sega SG-1000"}, {"sg-1000","SMS","Sega SG-1000"}, {"mastersystem","SMS","Sega Master System"},
	{"sms","SMS","Sega Master System"}, {"markiii","SMS","Sega Mark III"}, {"gamegear","GG","Sega Game Gear"},
	{"gg","GG","Sega Game Gear"}, {"megadrive","MD","Sega Mega Drive"}, {"md","MD","Sega Mega Drive"},
	{"genesis","MD","Sega Genesis"}, {"megacd","SEGACD","Sega Mega-CD"}, {"segacd","SEGACD","Sega CD"},
	{"sega32x","32X","Sega 32X"}, {"32x","32X","Sega 32X"}, {"dreamcast","DC","Sega Dreamcast"}, {"dc","DC","Sega Dreamcast"},
	{"naomi","NAOMI","Sega NAOMI"}, {"atomiswave","AW","Sammy Atomiswave"},
	{"pcengine","PCE","NEC PC Engine"}, {"pce","PCE","NEC PC Engine"}, {"tg16","PCE","NEC TurboGrafx-16"},
	{"tg-16","PCE","NEC TurboGrafx-16"}, {"turbografx16","PCE","NEC TurboGrafx-16"},
	{"pcenginecd","PCECD","NEC PC Engine CD"}, {"pcecd","PCECD","NEC PC Engine CD"}, {"tg-cd","PCECD","NEC TurboGrafx-CD"},
	{"tgcd","PCECD","NEC TurboGrafx-CD"}, {"turbografxcd","PCECD","NEC TurboGrafx-CD"},
	{"psx","PS","Sony PlayStation"}, {"ps1","PS","Sony PlayStation"}, {"ps","PS","Sony PlayStation"}, {"psp","PSP","Sony PSP"},
	{"neogeo","NG","SNK Neo Geo"}, {"ngp","NGP","SNK Neo Geo Pocket"}, {"ngpc","NGPC","SNK Neo Geo Pocket Color"},
	{"mame","MAME","Arcade - MAME 2003-Plus"}, {"mame2003plus","MAME","Arcade - MAME 2003-Plus"},
	{"fbneo","FBN","Arcade - FBNeo"}, {"fbn","FBN","Arcade - FBNeo"}, {"fba","FBN","Arcade - FBNeo"},
	{"cps1","CPS1","Capcom CPS1"}, {"cps2","CPS2","Capcom CPS2"}, {"cps3","CPS3","Capcom CPS3"},
	{"amiga","AMIGA","Commodore Amiga"}, {"pico8","P8","PICO-8"}, {"pico-8","P8","PICO-8"},
	{NULL,NULL,NULL}
};
// index of the alias for a top-level Roms folder path (or bare folder name) without "(TAG)", else -1
static int folderAlias(const char* path) {
	char canon[MAX_PATH]; const char* name = path;
	canonRomsPath(path, canon);
	if (prefixMatch(ROMS_PATH "/", canon)) {
		name = canon + strlen(ROMS_PATH) + 1;
		if (strchr(name, '/')) return -1; // a game or subfolder, not the system folder
	}
	else if (strchr(path, '/')) return -1;
	if (strchr(name, '(')) return -1;
	for (int i=0; folder_aliases[i][0]; i++) if (strcasecmp(name, folder_aliases[i][0])==0) return i;
	return -1;
}
#endif

void getDisplayName(const char* in_name, char* out_name) {
	char* tmp;
	char work_name[256];
#ifdef PP_FOLDER_ALIASES
	int alias = folderAlias(in_name);
	if (alias>=0) { strcpy(out_name, folder_aliases[alias][2]); return; }
#endif
	strcpy(work_name, in_name);
	strcpy(out_name, in_name);
	
	if (suffixMatch("/" PLATFORM, work_name)) { // hide platform from Tools path...
		tmp = strrchr(work_name, '/');
		tmp[0] = '\0';
	}
	
	// extract just the filename if necessary
	tmp = strrchr(work_name, '/');
	if (tmp) strcpy(out_name, tmp+1);
	
	// remove extension(s), eg. .p8.png
	while ((tmp = strrchr(out_name, '.'))!=NULL) {
		int len = strlen(tmp);
		if (len>2 && len<=5) tmp[0] = '\0'; // 1-4 letter extension plus dot (was 1-3, extended for .doom files)
		else break;
	}
	
	// remove trailing parens (round and square)
	strcpy(work_name, out_name);
	while ((tmp=strrchr(out_name, '('))!=NULL || (tmp=strrchr(out_name, '['))!=NULL) {
		if (tmp==out_name) break;
		tmp[0] = '\0';
		tmp = out_name;
	}
	
	// make sure we haven't nuked the entire name
	if (out_name[0]=='\0') strcpy(out_name, work_name);
	
	// remove trailing whitespace
	tmp = out_name + strlen(out_name) - 1;
    while(tmp>out_name && isspace((unsigned char)*tmp)) tmp--;
    tmp[1] = '\0';
}
int isRomsPath(const char* path) {
	return prefixMatch(ROMS_PATH "/", (char*)path) || prefixMatch(ROMS2_PATH "/", (char*)path);
}
void canonRomsPath(const char* in, char* out) {
	if (prefixMatch(ROMS2_PATH, (char*)in)) snprintf(out, MAX_PATH, "%s%s", ROMS_PATH, in + strlen(ROMS2_PATH));
	else if (out!=in) snprintf(out, MAX_PATH, "%s", in);
}
void getEmuName(const char* in_name, char* out_name) { // NOTE: both char arrays need to be MAX_PATH length!
	char* tmp;
	canonRomsPath(in_name, out_name); // BlinkUI: card 2 games use card 1's folder name
	tmp = out_name;
	
	// printf("--------\n  in_name: %s\n",in_name); fflush(stdout);
	
	// extract just the Roms folder name if necessary
	if (prefixMatch(ROMS_PATH, tmp)) {
		tmp += strlen(ROMS_PATH) + 1;
		char* tmp2 = strchr(tmp, '/');
		if (tmp2) tmp2[0] = '\0';
		// printf("    tmp1: %s\n", tmp);
		strcpy(out_name, tmp);
		tmp = out_name;
	}

#ifdef PP_FOLDER_ALIASES
	if (!strchr(tmp, '(')) {
		for (int i=0; folder_aliases[i][0]; i++) if (strcasecmp(tmp, folder_aliases[i][0])==0) { strcpy(out_name, folder_aliases[i][1]); return; }
	}
#endif
	// finally extract pak name from parenths if present
	tmp = strrchr(tmp, '(');
	if (tmp) {
		tmp += 1;
		// printf("    tmp2: %s\n", tmp);
		strcpy(out_name, tmp);
		tmp = strchr(out_name,')');
		tmp[0] = '\0';
	}
	
	// printf(" out_name: %s\n", out_name); fflush(stdout);
}
void getEmuPath(char* emu_name, char* pak_path) {
	sprintf(pak_path, "%s/Emus/%s/%s.pak/launch.sh", SDCARD_PATH, PLATFORM, emu_name);
	if (exists(pak_path)) return;
	sprintf(pak_path, "%s/Emus/%s.pak/launch.sh", PAKS_PATH, emu_name);
}

void normalizeNewline(char* line) {
	int len = strlen(line);
	if (len>1 && line[len-1]=='\n' && line[len-2]=='\r') { // windows!
		line[len-2] = '\n';
		line[len-1] = '\0';
	}
}
void trimTrailingNewlines(char* line) {
	int len = strlen(line);
	while (len>0 && line[len-1]=='\n') {
		line[len-1] = '\0'; // trim newline
		len -= 1;
	}
}
void trimSortingMeta(char** str) { // eg. `001) `
	// TODO: this code is suss
	char* safe = *str;
	while(isdigit(**str)) *str += 1; // ignore leading numbers

	if (*str[0]==')') { // then match a closing parenthesis
		*str += 1;
	}
	else { //  or bail, restoring the string to its original value
		*str = safe;
		return;
	}
	
	while(isblank(**str)) *str += 1; // ignore leading space
}

///////////////////////////////////////

int exists(char* path) {
	return access(path, F_OK)==0;
}
void touch(char* path) {
	close(open(path, O_RDWR|O_CREAT, 0777));
}
void putFile(char* path, char* contents) {
	FILE* file = fopen(path, "w");
	if (file) {
		fputs(contents, file);
		fclose(file);
	}
}
void getFile(char* path, char* buffer, size_t buffer_size) {
	FILE *file = fopen(path, "r");
	if (file) {
		fseek(file, 0L, SEEK_END);
		size_t size = ftell(file);
		if (size>buffer_size-1) size = buffer_size - 1;
		rewind(file);
		fread(buffer, sizeof(char), size, file);
		fclose(file);
		buffer[size] = '\0';
	}
}
char* allocFile(char* path) { // caller must free!
	char* contents = NULL;
	FILE *file = fopen(path, "r");
	if (file) {
		fseek(file, 0L, SEEK_END);
		size_t size = ftell(file);
		contents = calloc(size+1, sizeof(char));
		fseek(file, 0L, SEEK_SET);
		fread(contents, sizeof(char), size, file);
		fclose(file);
		contents[size] = '\0';
	}
	return contents;
}
int getInt(char* path) {
	int i = 0;
	FILE *file = fopen(path, "r");
	if (file!=NULL) {
		fscanf(file, "%i", &i);
		fclose(file);
	}
	return i;
}
void putInt(char* path, int value) {
	char buffer[8];
	sprintf(buffer, "%d", value);
	putFile(path, buffer);
}

uint64_t getMicroseconds(void) {
    uint64_t ret;
    struct timeval tv;

    gettimeofday(&tv, NULL);

    ret = (uint64_t)tv.tv_sec * 1000000;
    ret += (uint64_t)tv.tv_usec;

    return ret;
}