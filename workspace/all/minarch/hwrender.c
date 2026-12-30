// BlinkUI: libretro hardware rendering (GLES2/GLES3) for minarch, PaperPlaneOS only (mainline kernel + Mesa
// panfrost). Included from minarch.c. Design: the core gets its OWN EGL context (no surface, no sharing),
// renders into our framebuffer object; each frame is read back (glReadPixels at the core's own resolution)
// and handed to minarch's normal software path, so MinUI scaling, rotation, menu, save-state previews all
// work unchanged and the core's GL state never touches SDL's renderer. Every core call that may use GL is
// wrapped in HW_begin()/HW_end(), which save and restore whatever context the calling thread had.
// Stock rg35xxplus: libEGL won't give a display/context there (fbdev Mali), so SET_HW_RENDER returns false.
#include <dlfcn.h>
// platform side (rg35xxplus platform.c); weak so other platforms still link (then: readback path only)
SDL_Texture* PLAT_hwTexture(int w, int h, unsigned* gl_id) __attribute__((weak));
void PLAT_hwFreeTexture(SDL_Texture* t) __attribute__((weak));
void PLAT_hwFlip(SDL_Texture* t, int w, int h, double aspect, int flip_v) __attribute__((weak));

typedef void* EGLDisplay_; typedef void* EGLContext_; typedef void* EGLSurface_; typedef void* EGLConfig_;
#define HW_EGL_NONE 0x3038
#define HW_EGL_RENDERABLE_TYPE 0x3040
#define HW_EGL_OPENGL_ES2_BIT 0x0004
#define HW_EGL_OPENGL_ES3_BIT 0x0040
#define HW_EGL_CONTEXT_CLIENT_VERSION 0x3098
#define HW_EGL_CONTEXT_MINOR_VERSION 0x30FB
#define HW_EGL_DRAW 0x3059
#define HW_EGL_READ 0x305A
#define HW_EGL_OPENGL_ES_API 0x30A0

// GL constants (GLES2/3)
#define HW_GL_FRAMEBUFFER 0x8D40
#define HW_GL_RENDERBUFFER 0x8D41
#define HW_GL_COLOR_ATTACHMENT0 0x8CE0
#define HW_GL_DEPTH_ATTACHMENT 0x8D00
#define HW_GL_STENCIL_ATTACHMENT 0x8D20
#define HW_GL_FRAMEBUFFER_COMPLETE 0x8CD5
#define HW_GL_TEXTURE_2D 0x0DE1
#define HW_GL_RGBA 0x1908
#define HW_GL_UNSIGNED_BYTE 0x1401
#define HW_GL_TEXTURE_MIN_FILTER 0x2801
#define HW_GL_TEXTURE_MAG_FILTER 0x2800
#define HW_GL_NEAREST 0x2600
#define HW_GL_DEPTH24_STENCIL8 0x88F0
#define HW_GL_DEPTH_COMPONENT16 0x81A5
#define HW_GL_PACK_ALIGNMENT 0x0D05
#define HW_GL_VERSION 0x1F02
#define HW_GL_RENDERER 0x1F01
#define HW_GL_PIXEL_PACK_BUFFER 0x88EB
#define HW_GL_STREAM_READ 0x88E1
#define HW_GL_MAP_READ_BIT 0x0001
#define HW_GL_SYNC_GPU_COMMANDS_COMPLETE 0x9117
#define HW_GL_SYNC_FLUSH_COMMANDS_BIT 0x0001

static struct {
	int active;                         // core asked for HW rendering and we said yes
	int shared;                         // zero-copy: core context shares SDL's, renders into an SDL texture
	EGLContext_ sdl_ctx;
	SDL_Texture* sdl_tex;
	unsigned last_w, last_h;            // size of the last frame (menu capture)
	void (*Flush)(void);
	struct retro_hw_render_callback cb; // the core's callbacks (context_reset, ...)
	void* egl;                          // libEGL handle
	EGLDisplay_ dpy;
	EGLContext_ ctx;
	int fbo_w, fbo_h;
	unsigned fbo, tex, depth;
	int flip;                           // readback rows bottom-up -> flip (PP_HW_FLIP=1 inverts the default)
	uint8_t* rgba; size_t rgba_size;
	uint16_t* out; size_t out_size;
	// saved context of the calling thread (HW_begin/HW_end)
	EGLDisplay_ s_dpy; EGLContext_ s_ctx; EGLSurface_ s_draw, s_read;
	int depth_nest;
	// EGL
	EGLDisplay_ (*GetCurrentDisplay)(void);
	EGLContext_ (*GetCurrentContext)(void);
	EGLSurface_ (*GetCurrentSurface)(int);
	EGLDisplay_ (*GetDisplay)(void*);
	unsigned (*Initialize)(EGLDisplay_, int*, int*);
	unsigned (*BindAPI)(unsigned);
	unsigned (*ChooseConfig)(EGLDisplay_, const int*, EGLConfig_*, int, int*);
	EGLContext_ (*CreateContext)(EGLDisplay_, EGLConfig_, EGLContext_, const int*);
	unsigned (*DestroyContext)(EGLDisplay_, EGLContext_);
	unsigned (*MakeCurrent)(EGLDisplay_, EGLSurface_, EGLSurface_, EGLContext_);
	int (*GetError)(void);
	void* (*GetProcAddress)(const char*);
	// GL
	void (*GenFramebuffers)(int, unsigned*);
	void (*DeleteFramebuffers)(int, const unsigned*);
	void (*BindFramebuffer)(unsigned, unsigned);
	void (*FramebufferTexture2D)(unsigned, unsigned, unsigned, unsigned, int);
	void (*FramebufferRenderbuffer)(unsigned, unsigned, unsigned, unsigned);
	unsigned (*CheckFramebufferStatus)(unsigned);
	void (*GenRenderbuffers)(int, unsigned*);
	void (*DeleteRenderbuffers)(int, const unsigned*);
	void (*BindRenderbuffer)(unsigned, unsigned);
	void (*RenderbufferStorage)(unsigned, unsigned, int, int);
	void (*GenTextures)(int, unsigned*);
	void (*DeleteTextures)(int, const unsigned*);
	void (*BindTexture)(unsigned, unsigned);
	void (*TexImage2D)(unsigned, int, int, int, int, int, unsigned, unsigned, const void*);
	void (*TexParameteri)(unsigned, unsigned, int);
	void (*ReadPixels)(int, int, int, int, unsigned, unsigned, void*);
	void (*PixelStorei)(unsigned, int);
	const unsigned char* (*GetString)(unsigned);
	// GLES3 async readback (two pixel-pack buffers, one frame behind); absent = plain glReadPixels
	int async;
	unsigned pbo[2]; size_t pbo_size; void* fence[2]; unsigned pw[2], ph[2]; int cur, have[2];
	void (*GenBuffers)(int, unsigned*);
	void (*DeleteBuffers)(int, const unsigned*);
	void (*BindBuffer)(unsigned, unsigned);
	void (*BufferData)(unsigned, intptr_t, const void*, unsigned);
	void* (*MapBufferRange)(unsigned, intptr_t, intptr_t, unsigned);
	unsigned char (*UnmapBuffer)(unsigned);
	void* (*FenceSync)(unsigned, unsigned);
	unsigned (*ClientWaitSync)(void*, unsigned, uint64_t);
	void (*DeleteSync)(void*);
} hw;

static int HW_loadEGL(void) {
	if (hw.egl) return 1;
	hw.egl = dlopen("libEGL.so.1", RTLD_NOW|RTLD_GLOBAL);
	if (!hw.egl) { LOG_info("HW: no libEGL (%s)\n", dlerror()); return 0; }
	#define E(n) if (!(*(void**)&hw.n = dlsym(hw.egl, "egl" #n))) { LOG_info("HW: egl" #n " missing\n"); return 0; }
	E(GetCurrentDisplay) E(GetCurrentContext) E(GetCurrentSurface) E(GetDisplay) E(Initialize) E(BindAPI)
	E(ChooseConfig) E(CreateContext) E(DestroyContext) E(MakeCurrent) E(GetError) E(GetProcAddress)
	#undef E
	return 1;
}
static int HW_loadGL(void) {
	#define G(n) if (!(*(void**)&hw.n = hw.GetProcAddress("gl" #n))) { LOG_info("HW: gl" #n " missing\n"); return 0; }
	G(GenFramebuffers) G(DeleteFramebuffers) G(BindFramebuffer) G(FramebufferTexture2D) G(FramebufferRenderbuffer)
	G(CheckFramebufferStatus) G(GenRenderbuffers) G(DeleteRenderbuffers) G(BindRenderbuffer) G(RenderbufferStorage)
	G(GenTextures) G(DeleteTextures) G(BindTexture) G(TexImage2D) G(TexParameteri) G(ReadPixels) G(PixelStorei) G(GetString)
	#undef G
	#define A(n) (*(void**)&hw.n = hw.GetProcAddress("gl" #n))
	hw.async = A(GenBuffers) && A(DeleteBuffers) && A(BindBuffer) && A(BufferData) && A(MapBufferRange)
		&& A(UnmapBuffer) && A(FenceSync) && A(ClientWaitSync) && A(DeleteSync);
	#undef A
	char* e = getenv("PP_HW_SYNC"); if (e && *e == '1') hw.async = 0; // force the old blocking readback
	LOG_info("HW: readback %s\n", hw.async ? "async (2 PBOs, 1 frame behind)" : "blocking glReadPixels");
	return 1;
}

// make the core's context current (no surface) in this thread; nests
static void HW_begin(void) {
	if (!hw.active || !hw.ctx) return;
	if (hw.depth_nest++) return;
	hw.s_dpy = hw.GetCurrentDisplay(); hw.s_ctx = hw.GetCurrentContext();
	hw.s_draw = hw.GetCurrentSurface(HW_EGL_DRAW); hw.s_read = hw.GetCurrentSurface(HW_EGL_READ);
	if (hw.s_ctx != hw.ctx) hw.MakeCurrent(hw.dpy, NULL, NULL, hw.ctx);
}
static void HW_end(void) {
	if (!hw.active || !hw.ctx) return;
	if (--hw.depth_nest) return;
	if (hw.s_ctx == hw.ctx) return;
	if (hw.s_ctx) hw.MakeCurrent(hw.s_dpy, hw.s_draw, hw.s_read, hw.s_ctx);
	else hw.MakeCurrent(hw.dpy, NULL, NULL, NULL);
}

// inside a core call (begin/end nested): hand the thread back to SDL's context for a moment, then return
// to the core's. Used by the video callback, which shows the frame (SDL) while the core is mid retro_run.
static int HW_suspend(void) {
	if (!hw.active || !hw.ctx || !hw.depth_nest || hw.s_ctx == hw.ctx) return 0;
	if (hw.s_ctx) hw.MakeCurrent(hw.s_dpy, hw.s_draw, hw.s_read, hw.s_ctx);
	else hw.MakeCurrent(hw.dpy, NULL, NULL, NULL);
	return 1;
}
static void HW_resume(int was) {
	if (was) hw.MakeCurrent(hw.dpy, NULL, NULL, hw.ctx);
}
static uintptr_t HW_getFramebuffer(void) { return hw.fbo; }
static retro_proc_address_t HW_getProcAddress(const char* sym) {
	return (retro_proc_address_t)hw.GetProcAddress(sym);
}

// RETRO_ENVIRONMENT_SET_HW_RENDER
static bool HW_set(struct retro_hw_render_callback* cb) {
	unsigned major = 2, minor = 0;
	switch (cb->context_type) {
		case RETRO_HW_CONTEXT_OPENGLES2: break;
		case RETRO_HW_CONTEXT_OPENGLES3: major = 3; break;
		case RETRO_HW_CONTEXT_OPENGLES_VERSION: major = cb->version_major; minor = cb->version_minor; break;
		default: LOG_info("HW: context type %i not supported (GLES only)\n", cb->context_type); return false;
	}
	if (major > 3 || (major == 3 && minor > 1)) { LOG_info("HW: GLES %u.%u too new\n", major, minor); return false; }
	if (!HW_loadEGL()) return false;
	if (!hw.ctx) {
		hw.dpy = hw.GetCurrentDisplay(); // SDL's (minarch's main thread has the renderer's context current)
		if (!hw.dpy) { hw.dpy = hw.GetDisplay(NULL); if (hw.dpy) hw.Initialize(hw.dpy, NULL, NULL); }
		if (!hw.dpy) { LOG_info("HW: no EGL display\n"); return false; }
		hw.BindAPI(HW_EGL_OPENGL_ES_API);
		int cfg_attr[] = { HW_EGL_RENDERABLE_TYPE, major >= 3 ? HW_EGL_OPENGL_ES3_BIT : HW_EGL_OPENGL_ES2_BIT, HW_EGL_NONE };
		EGLConfig_ cfg = NULL; int n = 0;
		if (!hw.ChooseConfig(hw.dpy, cfg_attr, &cfg, 1, &n) || n < 1) { LOG_info("HW: no EGL config (0x%x)\n", hw.GetError()); return false; }
		int ctx_attr[] = { HW_EGL_CONTEXT_CLIENT_VERSION, (int)major, HW_EGL_CONTEXT_MINOR_VERSION, (int)minor, HW_EGL_NONE };
		// zero-copy needs the platform hooks and SDL's context (current here, main thread) to share with
		hw.sdl_ctx = hw.GetCurrentContext();
		char* rb = getenv("PP_HW_READBACK");
		if (PLAT_hwTexture && PLAT_hwFlip && hw.sdl_ctx && !(rb && *rb == '1')) {
			hw.ctx = hw.CreateContext(hw.dpy, cfg, hw.sdl_ctx, ctx_attr);
			if (hw.ctx) hw.shared = 1;
			else LOG_info("HW: shared context failed (0x%x), using readback\n", hw.GetError());
		}
		if (!hw.ctx) hw.ctx = hw.CreateContext(hw.dpy, cfg, NULL, ctx_attr);
		if (!hw.ctx) { LOG_info("HW: eglCreateContext GLES %u.%u failed (0x%x)\n", major, minor, hw.GetError()); return false; }
		hw.active = 1;
		HW_begin();
		int ok = HW_loadGL();
		if (ok) LOG_info("HW: GLES context %s / %s, %s\n", hw.GetString(HW_GL_VERSION), hw.GetString(HW_GL_RENDERER),
			hw.shared ? "zero-copy (shared with SDL)" : "readback");
		*(void**)&hw.Flush = hw.GetProcAddress("glFlush");
		HW_end();
		if (!ok) { hw.active = 0; hw.DestroyContext(hw.dpy, hw.ctx); hw.ctx = NULL; return false; }
	}
	hw.active = 1;
	hw.cb = *cb;
	cb->get_current_framebuffer = HW_getFramebuffer;
	cb->get_proc_address = HW_getProcAddress;
	hw.flip = cb->bottom_left_origin ? 1 : 0;
	char* f = getenv("PP_HW_FLIP"); if (f && *f == '1') hw.flip = !hw.flip;
	LOG_info("HW: core wants GLES %u.%u depth %i stencil %i bottom_left %i\n", major, minor, cb->depth, cb->stencil, cb->bottom_left_origin);
	return true;
}

// (re)create the framebuffer object; call with the core context current
static void HW_makeFBO(int w, int h) {
	if (w <= hw.fbo_w && h <= hw.fbo_h && hw.fbo) return;
	if (w < hw.fbo_w) w = hw.fbo_w;
	if (h < hw.fbo_h) h = hw.fbo_h;
	if (hw.fbo) {
		hw.DeleteFramebuffers(1, &hw.fbo); if (hw.depth) hw.DeleteRenderbuffers(1, &hw.depth); hw.depth = 0;
		if (!hw.sdl_tex) hw.DeleteTextures(1, &hw.tex);
	}
	hw.tex = 0;
	if (hw.shared) { // the colour buffer is an SDL texture (made with SDL's context current, shared with ours)
		int was = HW_suspend();
		if (hw.sdl_tex) PLAT_hwFreeTexture(hw.sdl_tex);
		hw.sdl_tex = PLAT_hwTexture(w, h, &hw.tex);
		HW_resume(was);
		if (!hw.sdl_tex) { hw.shared = 0; hw.tex = 0; LOG_info("HW: no SDL texture, using readback\n"); }
	}
	if (!hw.tex) {
		hw.GenTextures(1, &hw.tex);
		hw.BindTexture(HW_GL_TEXTURE_2D, hw.tex);
		hw.TexParameteri(HW_GL_TEXTURE_2D, HW_GL_TEXTURE_MIN_FILTER, HW_GL_NEAREST);
		hw.TexParameteri(HW_GL_TEXTURE_2D, HW_GL_TEXTURE_MAG_FILTER, HW_GL_NEAREST);
		hw.TexImage2D(HW_GL_TEXTURE_2D, 0, HW_GL_RGBA, w, h, 0, HW_GL_RGBA, HW_GL_UNSIGNED_BYTE, NULL);
	}
	hw.GenFramebuffers(1, &hw.fbo);
	hw.BindFramebuffer(HW_GL_FRAMEBUFFER, hw.fbo);
	hw.FramebufferTexture2D(HW_GL_FRAMEBUFFER, HW_GL_COLOR_ATTACHMENT0, HW_GL_TEXTURE_2D, hw.tex, 0);
	if (hw.cb.depth || hw.cb.stencil) {
		hw.GenRenderbuffers(1, &hw.depth);
		hw.BindRenderbuffer(HW_GL_RENDERBUFFER, hw.depth);
		hw.RenderbufferStorage(HW_GL_RENDERBUFFER, hw.cb.stencil ? HW_GL_DEPTH24_STENCIL8 : HW_GL_DEPTH_COMPONENT16, w, h);
		hw.FramebufferRenderbuffer(HW_GL_FRAMEBUFFER, HW_GL_DEPTH_ATTACHMENT, HW_GL_RENDERBUFFER, hw.depth);
		if (hw.cb.stencil) hw.FramebufferRenderbuffer(HW_GL_FRAMEBUFFER, HW_GL_STENCIL_ATTACHMENT, HW_GL_RENDERBUFFER, hw.depth);
	}
	unsigned st = hw.CheckFramebufferStatus(HW_GL_FRAMEBUFFER);
	hw.fbo_w = w; hw.fbo_h = h;
	LOG_info("HW: framebuffer %ix%i %s (0x%x)\n", w, h, st == HW_GL_FRAMEBUFFER_COMPLETE ? "ok" : "INCOMPLETE", st);
}

// after retro_load_game: framebuffer at the core's max size, then the core sets up its GL objects
static void HW_contextReset(unsigned max_w, unsigned max_h) {
	if (!hw.active) return;
	HW_begin();
	HW_makeFBO(max_w ? max_w : 640, max_h ? max_h : 480);
	if (hw.cb.context_reset) hw.cb.context_reset();
	HW_end();
}
// SET_GEOMETRY / SET_SYSTEM_AV_INFO
static void HW_resize(unsigned max_w, unsigned max_h) {
	if (!hw.active) return;
	HW_begin(); HW_makeFBO(max_w, max_h); HW_end();
}

// frame from the framebuffer -> tightly packed RGB565 (top row first) for minarch's normal path
static const void* HW_readFrame(unsigned w, unsigned h, unsigned* rw, unsigned* rh, size_t* pitch) {
	if (!hw.active || !hw.fbo || !w || !h) return NULL;
	if ((int)w > hw.fbo_w || (int)h > hw.fbo_h) { HW_resize(w, h); return NULL; } // core outgrew it: next frame
	size_t need = (size_t)w * h * 4;
	if (need > hw.rgba_size) { free(hw.rgba); hw.rgba = malloc(need); hw.rgba_size = need; }
	if ((size_t)w * h * 2 > hw.out_size) { free(hw.out); hw.out_size = (size_t)w * h * 2; hw.out = malloc(hw.out_size); }
	if (!hw.rgba || !hw.out) return NULL;
	static unsigned n = 0; static uint64_t us = 0, wait_us = 0; // CPU time in here, logged every 120 frames
	struct timespec t0, t1, tw; clock_gettime(CLOCK_MONOTONIC, &t0);
	const uint8_t* src = NULL; unsigned sw = w, sh = h;
	HW_begin();
	hw.BindFramebuffer(HW_GL_FRAMEBUFFER, hw.fbo);
	hw.PixelStorei(HW_GL_PACK_ALIGNMENT, 4);
	if (hw.async && !hw.shared) {
		if (need > hw.pbo_size) { // (re)make both buffers
			if (hw.pbo[0]) hw.DeleteBuffers(2, hw.pbo);
			for (int i = 0; i < 2; i++) if (hw.fence[i]) { hw.DeleteSync(hw.fence[i]); hw.fence[i] = NULL; }
			hw.GenBuffers(2, hw.pbo);
			for (int i = 0; i < 2; i++) {
				hw.BindBuffer(HW_GL_PIXEL_PACK_BUFFER, hw.pbo[i]);
				hw.BufferData(HW_GL_PIXEL_PACK_BUFFER, need, NULL, HW_GL_STREAM_READ);
				hw.have[i] = 0;
			}
			hw.pbo_size = need;
		}
		int c = hw.cur, p = c ^ 1;
		hw.BindBuffer(HW_GL_PIXEL_PACK_BUFFER, hw.pbo[c]); // this frame: GPU copies into the buffer, no wait
		hw.ReadPixels(0, 0, w, h, HW_GL_RGBA, HW_GL_UNSIGNED_BYTE, 0);
		if (hw.fence[c]) hw.DeleteSync(hw.fence[c]);
		hw.fence[c] = hw.FenceSync(HW_GL_SYNC_GPU_COMMANDS_COMPLETE, 0);
		hw.pw[c] = w; hw.ph[c] = h; hw.have[c] = 1;
		if (hw.have[p]) { // previous frame: normally finished by now
			clock_gettime(CLOCK_MONOTONIC, &tw);
			if (hw.fence[p]) { hw.ClientWaitSync(hw.fence[p], HW_GL_SYNC_FLUSH_COMMANDS_BIT, 100000000ull); hw.DeleteSync(hw.fence[p]); hw.fence[p] = NULL; }
			hw.BindBuffer(HW_GL_PIXEL_PACK_BUFFER, hw.pbo[p]);
			sw = hw.pw[p]; sh = hw.ph[p];
			const void* m = hw.MapBufferRange(HW_GL_PIXEL_PACK_BUFFER, 0, (intptr_t)sw * sh * 4, HW_GL_MAP_READ_BIT);
			struct timespec tm; clock_gettime(CLOCK_MONOTONIC, &tm);
			wait_us += (tm.tv_sec - tw.tv_sec) * 1000000ull + (tm.tv_nsec - tw.tv_nsec) / 1000;
			if (m) { memcpy(hw.rgba, m, (size_t)sw * sh * 4); src = hw.rgba; }
			hw.UnmapBuffer(HW_GL_PIXEL_PACK_BUFFER);
		}
		hw.BindBuffer(HW_GL_PIXEL_PACK_BUFFER, 0);
		hw.cur = p;
	}
	else {
		hw.ReadPixels(0, 0, w, h, HW_GL_RGBA, HW_GL_UNSIGNED_BYTE, hw.rgba);
		src = hw.rgba;
	}
	HW_end();
	if (!src) return NULL; // first async frame: nothing to show yet
	uint16_t* o = hw.out;
	for (unsigned y = 0; y < sh; y++) {
		const uint8_t* q = src + (size_t)(hw.flip ? sh - 1 - y : y) * sw * 4;
		for (unsigned x = 0; x < sw; x++, q += 4)
			*o++ = ((q[0] & 0xF8) << 8) | ((q[1] & 0xFC) << 3) | (q[2] >> 3);
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	us += (t1.tv_sec - t0.tv_sec) * 1000000ull + (t1.tv_nsec - t0.tv_nsec) / 1000;
	if (++n == 120) { LOG_info("HW: readback %ux%u avg %llu us/frame (waiting on GPU %llu us)\n", sw, sh,
		(unsigned long long)(us / n), (unsigned long long)(wait_us / n)); n = 0; us = 0; wait_us = 0; }
	*rw = sw; *rh = sh;
	*pitch = sw * 2;
	return hw.out;
}

// zero-copy frame: straight from the SDL texture to the screen (SDL's context), no CPU copy
static void HW_present(unsigned w, unsigned h, double aspect) {
	if (!hw.sdl_tex) return;
	hw.last_w = w; hw.last_h = h;
	static unsigned n = 0; static uint64_t sum_frame = 0, sum_flip = 0, max_frame = 0; static struct timespec last;
	struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
	if (hw.Flush) hw.Flush(); // core's drawing done before SDL samples the texture
	int was = HW_suspend();
	PLAT_hwFlip(hw.sdl_tex, w, h, aspect, hw.flip);
	HW_resume(was);
	clock_gettime(CLOCK_MONOTONIC, &t1);
	uint64_t flip = (t1.tv_sec - t0.tv_sec) * 1000000ull + (t1.tv_nsec - t0.tv_nsec) / 1000;
	uint64_t frame = last.tv_sec ? (t1.tv_sec - last.tv_sec) * 1000000ull + (t1.tv_nsec - last.tv_nsec) / 1000 : 0;
	last = t1; sum_flip += flip; sum_frame += frame; if (frame > max_frame) max_frame = frame;
	if (++n == 120) { // frame = time between presents; flip = SDL draw + swap (vsync/GPU wait) part of it
		LOG_info("HW: %ux%u frame avg %llu us (max %llu), present %llu us\n", w, h, (unsigned long long)(sum_frame / n),
			(unsigned long long)max_frame, (unsigned long long)(sum_flip / n));
		n = 0; sum_frame = sum_flip = max_frame = 0;
	}
}

// RetroArch order: the core's context_destroy runs BEFORE retro_unload_game (PPSSPP frees its context in
// unload_game, so calling it after = NULL crash on quit). Called once; HW_destroy skips it afterwards.
static void HW_contextDestroy(void) {
	if (!hw.active || !hw.cb.context_destroy) return;
	HW_begin(); hw.cb.context_destroy(); HW_end();
	hw.cb.context_destroy = NULL;
}
static void HW_destroy(void) {
	if (!hw.active) return;
	HW_begin();
	if (hw.cb.context_destroy) hw.cb.context_destroy();
	if (hw.fbo) { hw.DeleteFramebuffers(1, &hw.fbo); hw.DeleteTextures(1, &hw.tex); if (hw.depth) hw.DeleteRenderbuffers(1, &hw.depth); }
	if (hw.sdl_tex) { int was = HW_suspend(); PLAT_hwFreeTexture(hw.sdl_tex); HW_resume(was); hw.sdl_tex = NULL; }
	hw.fbo = hw.tex = hw.depth = 0; hw.fbo_w = hw.fbo_h = 0;
	if (hw.pbo[0]) { hw.DeleteBuffers(2, hw.pbo); hw.pbo[0] = hw.pbo[1] = 0; hw.pbo_size = 0; }
	for (int i = 0; i < 2; i++) { if (hw.fence[i]) hw.DeleteSync(hw.fence[i]); hw.fence[i] = NULL; hw.have[i] = 0; }
	HW_end();
	hw.DestroyContext(hw.dpy, hw.ctx); hw.ctx = NULL; hw.active = 0; hw.shared = 0;
}
