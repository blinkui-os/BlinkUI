#ifdef PP_DIAG // dev builds only: release builds get the empty stubs at the end
// BlinkUI: tiny sampling profiler (PP_PROF=1, 64-bit test builds). SIGPROF at 1 kHz of process CPU time, the
// interrupted PC per thread kind is binned by shared object + 4 KB page (dladdr); summary written at exit
// to $LOGS_PATH/pp-prof.txt. JIT code shows as "[anon]".
#if defined(__aarch64__)
#include <signal.h>
#include <sys/time.h>
#include <ucontext.h>
#include <execinfo.h>
#include <string.h>
typedef struct { const char *dli_fname; void *dli_fbase; const char *dli_sname; void *dli_saddr; } pp_Dl_info;
extern int pp_dladdr(const void*, pp_Dl_info*) __asm__("dladdr");
#define Dl_info pp_Dl_info
#define PROF_N 8192
static uintptr_t prof_pc[PROF_N]; static unsigned prof_cnt[PROF_N]; static volatile unsigned prof_total, prof_lost;
static void prof_handler(int sig, siginfo_t* si, void* uc_) {
	ucontext_t* uc = uc_; uintptr_t pc = uc->uc_mcontext.pc & ~(uintptr_t)0xff; // 256-byte bins
	unsigned h = (pc >> 8) * 2654435761u % PROF_N;
	for (int i = 0; i < 32; i++, h = (h + 1) % PROF_N) {
		if (prof_pc[h] == pc) { __atomic_add_fetch(&prof_cnt[h], 1, __ATOMIC_RELAXED); goto done; }
		if (prof_pc[h] == 0 && __atomic_compare_exchange_n(&prof_pc[h], &(uintptr_t){0}, pc, 0, __ATOMIC_RELAXED, __ATOMIC_RELAXED)) {
			__atomic_add_fetch(&prof_cnt[h], 1, __ATOMIC_RELAXED); goto done; }
		if (prof_pc[h] == pc) { __atomic_add_fetch(&prof_cnt[h], 1, __ATOMIC_RELAXED); goto done; }
	}
	prof_lost++;
done:
	prof_total++;
}
static void prof_start(void) {
	char* e = getenv("PP_PROF"); if (!e || *e != '1') return;
	struct sigaction sa = {0}; sa.sa_sigaction = prof_handler; sa.sa_flags = SA_SIGINFO | SA_RESTART;
	sigaction(SIGPROF, &sa, NULL);
	struct itimerval it = { {0, 1000}, {0, 1000} }; setitimer(ITIMER_PROF, &it, NULL);
}
static int prof_cmp(const void* a, const void* b) { return (int)prof_cnt[*(int*)b] - (int)prof_cnt[*(int*)a]; }
static void prof_stop(void) {
	if (!prof_total) return;
	struct itimerval it = {0}; setitimer(ITIMER_PROF, &it, NULL);
	char path[512]; snprintf(path, sizeof(path), "%s/pp-prof.txt", getenv("LOGS_PATH") ? getenv("LOGS_PATH") : "/tmp");
	FILE* f = fopen(path, "a"); if (!f) return;
	static int idx[PROF_N]; int n = 0;
	for (int i = 0; i < PROF_N; i++) if (prof_cnt[i]) idx[n++] = i;
	qsort(idx, n, sizeof(int), prof_cmp);
	// per object totals
	const char* names[64]; unsigned tot[64]; int no = 0;
	for (int k = 0; k < n; k++) {
		Dl_info di; const char* nm = pp_dladdr((void*)prof_pc[idx[k]], &di) && di.dli_fname ? di.dli_fname : "[anon]";
		const char* b = strrchr(nm, '/'); nm = b ? b + 1 : nm;
		int j; for (j = 0; j < no; j++) if (!strcmp(names[j], nm)) break;
		if (j == no && no < 64) { names[no] = nm; tot[no++] = 0; }
		if (j < 64) tot[j] += prof_cnt[idx[k]];
	}
	fprintf(f, "== %u samples (%u lost)\n", prof_total, prof_lost);
	for (int j = 0; j < no; j++) fprintf(f, "obj %5.1f%% %s\n", 100.0 * tot[j] / prof_total, names[j]);
	for (int k = 0; k < n && k < 80; k++) {
		Dl_info di; uintptr_t pc = prof_pc[idx[k]];
		int ok = pp_dladdr((void*)pc, &di) && di.dli_fname;
		const char* b = ok ? strrchr(di.dli_fname, '/') : NULL;
		fprintf(f, "%5.1f%% %s+0x%lx %s\n", 100.0 * prof_cnt[idx[k]] / prof_total, ok ? (b ? b + 1 : di.dli_fname) : "[anon]",
			ok ? (unsigned long)(pc - (uintptr_t)di.dli_fbase) : (unsigned long)pc, ok && di.dli_sname ? di.dli_sname : "");
	}
	{ // where the objects are (JIT = anon inside or near the core's mappings)
		FILE* m = fopen("/proc/self/maps", "r"); char line[512];
		if (m) { while (fgets(line, sizeof(line), m)) if (strstr(line, "_libretro.so") || strstr(line, "rwxp") || strstr(line, "r-xp 00000000 00:00")) fprintf(f, "map %s", line); fclose(m); }
	}
	fclose(f);
}
#else
static void prof_start(void) {}
static void prof_stop(void) {}
#endif
// BlinkUI: crash note (PP_PROF=1): where a SIGSEGV/SIGILL/SIGBUS/SIGABRT happened, written to stderr (the pak's
// log). A core that installs its own handler (Flycast fastmem) replaces this one for SIGSEGV.
#include <signal.h>
#include <ucontext.h>
#include <execinfo.h>
typedef struct { const char *dli_fname; void *dli_fbase; const char *dli_sname; void *dli_saddr; } pp_Dl_info2;
extern int pp_dladdr2(const void*, pp_Dl_info2*) __asm__("dladdr");
static void crash_handler(int sig, siginfo_t* si, void* uc_) {
	ucontext_t* uc = uc_;
#if defined(__aarch64__)
	uintptr_t pc = uc->uc_mcontext.pc, lr = uc->uc_mcontext.regs[30];
#else
	uintptr_t pc = uc->uc_mcontext.arm_pc, lr = uc->uc_mcontext.arm_lr;
#endif
	uintptr_t a[2] = { pc, lr };
	for (int i = 0; i < 2; i++) {
		pp_Dl_info2 di; int ok = pp_dladdr2((void*)a[i], &di) && di.dli_fname;
		fprintf(stderr, "PP CRASH sig %d addr %p %s %p = %s+0x%lx %s\n", sig, si->si_addr, i ? "lr" : "pc", (void*)a[i],
			ok ? di.dli_fname : "?", ok ? (unsigned long)(a[i] - (uintptr_t)di.dli_fbase) : 0UL, ok && di.dli_sname ? di.dli_sname : "");
	}
	char comm[32] = "?"; FILE* cf = fopen("/proc/thread-self/comm", "r");
	if (cf) { if (fgets(comm, sizeof(comm), cf)) comm[strcspn(comm, "\n")] = 0; fclose(cf); }
	fprintf(stderr, "PP CRASH si_code %d si_pid %d thread '%s'\n", si->si_code, (int)si->si_pid, comm);
	void* bt[32]; int n = backtrace(bt, 32);   // from inside the handler: frames through the signal frame
	for (int i = 0; i < n; i++) {
		pp_Dl_info2 di; int ok = pp_dladdr2(bt[i], &di) && di.dli_fname;
		fprintf(stderr, "PP BT %2d %p = %s+0x%lx %s\n", i, bt[i], ok ? di.dli_fname : "?",
			ok ? (unsigned long)((uintptr_t)bt[i] - (uintptr_t)di.dli_fbase) : 0UL, ok && di.dli_sname ? di.dli_sname : "");
	}
	fflush(stderr);
	signal(sig, SIG_DFL); raise(sig);
}
static void crash_start(void) {
	char* e = getenv("PP_PROF"); if (!e || *e != '1') return;
	struct sigaction sa = {0}; sa.sa_sigaction = crash_handler; sa.sa_flags = SA_SIGINFO;
	int s[] = { SIGSEGV, SIGILL, SIGBUS, SIGABRT, SIGFPE };
	for (int i = 0; i < 5; i++) sigaction(s[i], &sa, NULL);
}

#else
static void prof_start(void) {}
static void prof_stop(void) {}
static void crash_start(void) {}
#endif
