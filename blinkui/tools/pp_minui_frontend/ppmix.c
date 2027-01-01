// ppmix: list / prepare the ALSA controls of card 0 on PaperPlaneOS (armhf, alsa-lib).
//   ppmix list            print every control, its items and values
//   ppmix auto            switch on "* Playback Switch", point "* Mux" at a speaker item, then list
//   ppmix set NAME VALUE  integer value or enum item name, all channels
#include <alsa/asoundlib.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>

static void show(snd_hctl_elem_t* e) {
	snd_ctl_elem_info_t* info; snd_ctl_elem_value_t* val;
	snd_ctl_elem_info_alloca(&info); snd_ctl_elem_value_alloca(&val);
	snd_hctl_elem_info(e, info); snd_hctl_elem_read(e, val);
	snd_ctl_elem_type_t t = snd_ctl_elem_info_get_type(info);
	unsigned n = snd_ctl_elem_info_get_count(info);
	printf("'%s' %s", snd_hctl_elem_get_name(e), snd_ctl_elem_type_name(t));
	if (t==SND_CTL_ELEM_TYPE_INTEGER) printf(" [%ld..%ld]", snd_ctl_elem_info_get_min(info), snd_ctl_elem_info_get_max(info));
	if (t==SND_CTL_ELEM_TYPE_ENUMERATED) {
		unsigned k = snd_ctl_elem_info_get_items(info); printf(" {");
		for (unsigned i=0;i<k;i++) { snd_ctl_elem_info_set_item(info,i); snd_hctl_elem_info(e,info); printf("%s%u:%s", i?", ":"", i, snd_ctl_elem_info_get_item_name(info)); }
		printf("}");
	}
	printf(" =");
	for (unsigned i=0;i<n;i++) {
		if (t==SND_CTL_ELEM_TYPE_BOOLEAN || t==SND_CTL_ELEM_TYPE_INTEGER) printf(" %ld", snd_ctl_elem_value_get_integer(val,i));
		else if (t==SND_CTL_ELEM_TYPE_ENUMERATED) printf(" %u", snd_ctl_elem_value_get_enumerated(val,i));
	}
	printf("\n");
}

static int setv(snd_hctl_elem_t* e, const char* v) {
	snd_ctl_elem_info_t* info; snd_ctl_elem_value_t* val;
	snd_ctl_elem_info_alloca(&info); snd_ctl_elem_value_alloca(&val);
	snd_hctl_elem_info(e, info); snd_hctl_elem_read(e, val);
	snd_ctl_elem_type_t t = snd_ctl_elem_info_get_type(info);
	unsigned n = snd_ctl_elem_info_get_count(info);
	long x = 0;
	if (t==SND_CTL_ELEM_TYPE_ENUMERATED) {
		unsigned k = snd_ctl_elem_info_get_items(info), i;
		for (i=0;i<k;i++) { snd_ctl_elem_info_set_item(info,i); snd_hctl_elem_info(e,info); if (!strcasecmp(snd_ctl_elem_info_get_item_name(info), v)) break; }
		if (i==k) return -1;
		for (unsigned c=0;c<n;c++) snd_ctl_elem_value_set_enumerated(val,c,i);
	} else {
		x = atol(v);
		for (unsigned c=0;c<n;c++) snd_ctl_elem_value_set_integer(val,c,x);
	}
	return snd_hctl_elem_write(e, val);
}

int main(int argc, char** argv) {
	snd_hctl_t* h;
	if (snd_hctl_open(&h, "hw:0", 0)<0 || snd_hctl_load(h)<0) { fprintf(stderr, "ppmix: cannot open hw:0\n"); return 1; }
	const char* mode = argc>1 ? argv[1] : "list";
	if (!strcmp(mode,"set") && argc>3) {
		for (snd_hctl_elem_t* e=snd_hctl_first_elem(h); e; e=snd_hctl_elem_next(e))
			if (!strcmp(snd_hctl_elem_get_name(e), argv[2])) { int r=setv(e, argv[3]); printf("set '%s'=%s rc=%d\n", argv[2], argv[3], r); show(e); }
	}
	else if (!strcmp(mode,"auto")) {
		for (snd_hctl_elem_t* e=snd_hctl_first_elem(h); e; e=snd_hctl_elem_next(e)) {
			const char* name = snd_hctl_elem_get_name(e);
			snd_ctl_elem_info_t* info; snd_ctl_elem_info_alloca(&info); snd_hctl_elem_info(e, info);
			snd_ctl_elem_type_t t = snd_ctl_elem_info_get_type(info);
			if (t==SND_CTL_ELEM_TYPE_BOOLEAN && strstr(name,"Playback Switch")) printf("auto on '%s' rc=%d\n", name, setv(e,"1"));
			if (t==SND_CTL_ELEM_TYPE_ENUMERATED && strstr(name,"Mux")) {
				unsigned k = snd_ctl_elem_info_get_items(info);
				for (unsigned i=0;i<k;i++) { snd_ctl_elem_info_set_item(info,i); snd_hctl_elem_info(e,info);
					const char* it = snd_ctl_elem_info_get_item_name(info);
					if (strcasestr(it,"spk") || strcasestr(it,"speaker")) { printf("auto mux '%s'='%s' rc=%d\n", name, it, setv(e,it)); break; } }
			}
		}
		for (snd_hctl_elem_t* e=snd_hctl_first_elem(h); e; e=snd_hctl_elem_next(e)) show(e);
	}
	else for (snd_hctl_elem_t* e=snd_hctl_first_elem(h); e; e=snd_hctl_elem_next(e)) show(e);
	snd_hctl_close(h);
	return 0;
}
