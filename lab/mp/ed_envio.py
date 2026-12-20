import os
os.chdir(r'E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\plugin')


def load(f):
    t = open(f, encoding='utf-8', newline='').read()
    return t.replace('\r\n', '\n'), '\r\n' in t


def sub(f, *prs):
    t, crlf = load(f)
    for a, b in prs:
        assert t.count(a) == 1, (f, a, t.count(a))
        t = t.replace(a, b)
    return f, (t.replace('\n', '\r\n') if crlf else t)


out = []
c, crlf = load('src/custom.c')
c = c[:c.index('// ---- prueba de envío')]
c = c.replace('''// y prueba de envío de ficheros (mpdbg cmd 30) que mide la velocidad del enlace ad-hoc.
''', '''// envío de la canción al invitado y lista de canciones recibidas (quedárselas o borrarlas).
''')
c += r'''// ---- rutas ----
// Carpetas dentro de MUSIC (el juego y rbcustoms ignoran las dos primeras):
//   TMP_X   = lo que se está recibiendo     COPIA_X = la versión que ya tenía el jugador     X = la que se usa
#define NFILES 4
static const char *const f_suf[NFILES] = {".rbu", ".ATM", "_PREVIEW.AT3", 0};   // el 3 es BEATMATCH.STR.EDAT (sin prefijo)
static void p_dir(char *o, const char *pre, const char *x) { mini_snprintf(o, 192, MUSIC "%s%s", pre, x); }
static void p_file(char *o, const char *pre, const char *x, int k) {
    if (f_suf[k]) mini_snprintf(o, 192, MUSIC "%s%s/%s%s", pre, x, x, f_suf[k]);
    else mini_snprintf(o, 192, MUSIC "%s%s/BEATMATCH.STR.EDAT", pre, x);
}
static int exists(const char *pre, const char *x) {
    static SceIoStat st; char p[192]; p_dir(p, pre, x);
    memset(&st, 0, sizeof(st));
    return sceIoGetstat(p, &st) >= 0;
}
static int ren(const char *pa, const char *x, const char *pb) {     // sceIoRename: el destino es solo el nombre nuevo
    char a[192], b[192]; p_dir(a, pa, x); mini_snprintf(b, sizeof(b), "%s%s", pb, x);
    int r = sceIoRename(a, b);
    logf("custom: %s%s -> %s : %08x", pa, x, b, r);
    return r >= 0;
}
static void rm_dir(const char *pre, const char *x) {                // solo sus ficheros y la carpeta vacía
    char p[192], d[192];
    if (!name_ok(x)) return;
    for (int k = 0; k < NFILES; k++) { p_file(p, pre, x, k); sceIoRemove(p); }
    p_dir(d, pre, x);
    int r = sceIoRmdir(d);
    logf("custom: borrada %s%s : %08x", pre, x, r);
}

// ---- lista de recibidas (en disco: sobrevive a un corte) ----
Recv g_recv[RECV_MAX]; volatile int g_recv_n;
#define RPATH PLUGIN_DIR "recibidas.bin"
#define RMAGIC 0x31564352
static int rec_save(void) {
    int fd = sceIoOpen(RPATH, PSP_O_WRONLY | PSP_O_CREAT | PSP_O_TRUNC, 0777);
    if (fd < 0) return 0;
    u32 h[2] = {RMAGIC, g_recv_n};
    int n = g_recv_n * (int)sizeof(Recv), ok = sceIoWrite(fd, h, 8) == 8 && sceIoWrite(fd, g_recv, n) == n;
    sceIoClose(fd);
    return ok;
}
static void rec_drop(int i) {
    for (; i + 1 < g_recv_n; i++) g_recv[i] = g_recv[i + 1];
    g_recv_n--;
    rec_save();
}
// Al arrancar: cargar la lista y deshacer un cambio a medias (si falta X y está COPIA_X, la del jugador vuelve a su sitio).
void recv_boot(void) {
    u32 h[2];
    int fd = sceIoOpen(RPATH, PSP_O_RDONLY, 0);
    if (fd >= 0) {
        if (sceIoRead(fd, h, 8) == 8 && h[0] == RMAGIC && h[1] <= RECV_MAX &&
            sceIoRead(fd, g_recv, h[1] * sizeof(Recv)) == (int)(h[1] * sizeof(Recv))) g_recv_n = (int)h[1];
        sceIoClose(fd);
    }
    for (int i = g_recv_n - 1; i >= 0; i--) {
        Recv *r = &g_recv[i];
        r->folder[FP_NAME - 1] = r->title[FP_NAME - 1] = r->artist[FP_NAME - 1] = 0;
        if (!name_ok(r->folder)) { rec_drop(i); continue; }
        if (exists("TMP_", r->folder)) rm_dir("TMP_", r->folder);
        if (!exists("", r->folder)) {
            if (r->had_own && exists("COPIA_", r->folder)) ren("COPIA_", r->folder, "");
            rec_drop(i);
        }
    }
}
static Recv *rec_find(const char *x) {
    for (int i = 0; i < g_recv_n; i++) if (!memcmp(g_recv[i].folder, x, strlen(x) + 1)) return &g_recv[i];
    return 0;
}
// TMP_X está completa y comprobada: ponerla en su sitio sin perder nunca la del jugador.
static int commit(const char *x, u32 fp, u32 size) {
    Recv *r = rec_find(x);
    if (r && exists("", x)) {
        if (compute(x) != r->fp) return 0;            // la ha cambiado él: no la tocamos
        rm_dir("", x);
        if (exists("", x)) return 0;                  // no se pudo borrar del todo
        r->fp = fp; r->size = size;
        if (!rec_save()) return 0;
        return ren("TMP_", x, "");
    }
    if (r) rec_drop((int)(r - g_recv));
    if (g_recv_n >= RECV_MAX) return 0;
    int own = exists("", x);
    if (own && exists("COPIA_", x)) return 0;         // hay una copia de antes: mejor no seguir
    r = &g_recv[g_recv_n];
    memset(r, 0, sizeof(*r));
    strncpy(r->folder, x, FP_NAME - 1);
    char p[192]; p_file(p, "TMP_", x, 0);
    int fd = sceIoOpen(p, PSP_O_RDONLY, 0);
    if (fd >= 0) {
        if (sceIoRead(fd, buf, 100) == 100) { memcpy(r->title, buf + 4, FP_NAME - 1); memcpy(r->artist, buf + 52, FP_NAME - 1); }
        sceIoClose(fd);
    }
    r->fp = fp; r->size = size; r->had_own = own; r->keep = !own;
    g_recv_n++;
    if (!rec_save()) { g_recv_n--; return 0; }        // sin apuntarla no se toca nada
    if (own && !ren("", x, "COPIA_")) { rec_drop(g_recv_n - 1); return 0; }
    if (!ren("TMP_", x, "")) { if (own) ren("COPIA_", x, ""); rec_drop(g_recv_n - 1); return 0; }
    return 1;
}
// Aplicar lo elegido. La recibida solo se borra si sigue siendo exactamente la recibida.
volatile int g_recv_apply, g_recv_fail;
Recv g_recv_done[RECV_MAX]; volatile int g_recv_done_n;
static void apply_tick(void) {
    if (!g_recv_apply) return;
    g_recv_fail = 0; g_recv_done_n = 0;
    for (int i = g_recv_n - 1; i >= 0; i--) {
        Recv *r = &g_recv[i];
        int ok = 1;
        if (r->keep) { if (r->had_own && exists("COPIA_", r->folder)) { rm_dir("COPIA_", r->folder); ok = !exists("COPIA_", r->folder); } }
        else if (r->had_own && !exists("COPIA_", r->folder)) ok = 1;                         // X es la del jugador
        else if (exists("", r->folder) && compute(r->folder) != r->fp) { logf("custom: %s ha cambiado; no se borra", r->folder); }
        else {
            rm_dir("", r->folder);
            ok = !exists("", r->folder);
            if (ok && r->had_own) ok = ren("COPIA_", r->folder, "");
        }
        if (!ok) { g_recv_fail++; continue; }
        g_recv_done[g_recv_done_n++] = *r;
        rec_drop(i);
    }
    fp_reset();
    g_recv_apply = 0;
}

// ---- envío: ventana deslizante con acuses por trozo; cada fichero va en trozos de CH bytes ----
#define XPORT 0x0D16
#define XMAG  0x32504D42
#define CH    1200
#define WIN   64
#define RTO   80000
#define XMAXF (64 * 1024 * 1024)
enum { XT_DATA, XT_ACK, XT_META };
typedef struct { u32 magic; u8 type, id, p0, p1; u32 seq, len, crc; u8 d[CH]; } XP;
#define XH ((int)(sizeof(XP) - CH))
static XP xp, xr;
static u8 bc[6] = {255, 255, 255, 255, 255, 255};
static u32 fsize[NFILES], ffirst[NFILES + 1];
static char xfolder[FP_NAME];
static u32 xfp;
static u8 xid, xsend;
volatile int g_x_busy, g_x_stop, g_x_ok, g_x_done; volatile u32 g_x_cur, g_x_total;
int g_x_drop;                              // pruebas: perder 1 de cada N

static u32 layout(void) {                  // nº total de trozos; bytes totales en g_x_total
    u32 n = 0, b = 0;
    for (int k = 0; k < NFILES; k++) { ffirst[k] = n; n += (fsize[k] + CH - 1) / CH; b += fsize[k]; }
    ffirst[NFILES] = n; g_x_total = b;
    return n;
}
static int which(u32 seq) { int k = 0; while (k < NFILES - 1 && seq >= ffirst[k + 1]) k++; return k; }
static u32 clen(u32 seq, int k) { u32 o = (seq - ffirst[k]) * CH; return fsize[k] - o < CH ? fsize[k] - o : CH; }
static int fd_[NFILES];

static void xp_head(int type, u32 seq, u32 len) { xp.magic = XMAG; xp.type = type; xp.id = xid; xp.p0 = xp.p1 = 0; xp.seq = seq; xp.len = len; xp.crc = 0; }
static void send_ack(int s, u32 base, const u8 *got) {             // base + mapa de los 64 siguientes
    xp_head(XT_ACK, base, 8);
    memset(xp.d, 0, 8);
    for (int i = 0; i < WIN; i++) if (got[(base + i) % WIN]) xp.d[i >> 3] |= 1 << (i & 7);
    sceNetAdhocPdpSend(s, bc, XPORT, &xp, XH + 8, 0, 1);
}
static int recv_one(int s) {
    u8 mac[6]; unsigned short port; int len = sizeof(XP);
    if (sceNetAdhocPdpRecv(s, mac, &port, &xr, &len, 0, 1) < 0) return 0;
    if (len < XH || xr.magic != XMAG || xr.id != xid || xr.len > CH || len < XH + (int)xr.len) return -1;
    return 1;
}

static int do_send(int s) {
    char p[192];
    for (int k = 0; k < NFILES; k++) {
        p_file(p, "", xfolder, k);
        fd_[k] = sceIoOpen(p, PSP_O_RDONLY, 0);
        fsize[k] = fd_[k] >= 0 ? (u32)sceIoLseek32(fd_[k], 0, PSP_SEEK_END) : 0;
    }
    u32 total = layout(), base = 0, next = 0, sent = 0, resent = 0;
    static u32 when[WIN]; static u8 okc[WIN];
    memset(okc, 0, sizeof(okc));
    u32 t0 = sceKernelGetSystemTimeLow(), last = t0, lmeta = 0; int started = 0;
    while (!g_x_stop) {
        u32 now = sceKernelGetSystemTimeLow(); int got = 0, r;
        for (int i = 0; i < 64 && (r = recv_one(s)); i++) {
            if (r < 0 || xr.type != XT_ACK || xr.seq > total || xr.seq < base || xr.len < 8) continue;
            started = 1; got = 1; last = now;
            while (base < xr.seq) { okc[base % WIN] = 0; base++; }
            if (next < base) next = base;
            for (int b = 0; b < WIN; b++) if (xr.d[b >> 3] & (1 << (b & 7))) okc[(base + b) % WIN] = 1;
        }
        if (base == total && started) break;
        if (now - last > 10000000) { logf("envio: sin respuesta"); return 0; }
        if (!started) {
            if (now - lmeta > 100000) { lmeta = now; xp_head(XT_META, total, 16); memcpy(xp.d, fsize, 16); sceNetAdhocPdpSend(s, bc, XPORT, &xp, XH + 16, 0, 1); }
        } else {
            int room = 24;
            for (u32 q = base; q < base + WIN && q < total && room; q++) {
                if (q < next ? (okc[q % WIN] || now - when[q % WIN] < RTO) : 0) continue;
                int k = which(q); u32 n = clen(q, k);
                sceIoLseek32(fd_[k], (q - ffirst[k]) * CH, PSP_SEEK_SET);
                xp_head(XT_DATA, q, n);
                if (sceIoRead(fd_[k], xp.d, n) != (int)n) { logf("envio: no se puede leer"); return 0; }
                xp.crc = crc_add(0xFFFFFFFFu, xp.d, n);
                if (q >= next) { next = q + 1; okc[q % WIN] = 0; } else resent++;
                when[q % WIN] = now; sent++; room--;
                if (g_x_drop && sent % g_x_drop == 0) continue;
                if (sceNetAdhocPdpSend(s, bc, XPORT, &xp, XH + n, 0, 1) < 0) { when[q % WIN] = now - RTO; break; }
            }
        }
        g_x_cur = (u32)((u64)g_x_total * base / (total ? total : 1));
        if (!got) sceKernelDelayThread(1000);
    }
    u32 ms = (sceKernelGetSystemTimeLow() - t0) / 1000 + 1;
    logf("envio: %s %d/%d trozos, %d bytes en %d ms, %d KB/s, repetidos %d", base == total ? "completo" : "cortado", base, total, g_x_total, ms, g_x_total / ms, resent);
    return base == total;
}
static int do_recv(int s) {
    char p[192]; static u8 got_[WIN];
    memset(got_, 0, sizeof(got_));
    if (exists("TMP_", xfolder)) rm_dir("TMP_", xfolder);
    u32 total = 0, base = 0, t0 = sceKernelGetSystemTimeLow(), last = t0, lack = t0; int begun = 0, dirty = 0, r;
    while (!g_x_stop) {
        u32 now = sceKernelGetSystemTimeLow(); int any = 0;
        for (int i = 0; i < 64 && (r = recv_one(s)); i++) {
            if (r < 0) continue;
            any = 1;
            if (xr.type == XT_META && !begun && xr.len == 16) {
                memcpy(fsize, xr.d, 16);
                for (int k = 0; k < NFILES; k++) if (fsize[k] > XMAXF) return 0;
                if (!fsize[0] || !fsize[1] || !fsize[3]) return 0;    // partitura, audio y BEATMATCH son obligatorios
                total = layout();
                if (total != xr.seq) return 0;
                p_dir(p, "TMP_", xfolder);
                if (sceIoMkdir(p, 0777) < 0) { logf("recibo: no se puede crear la carpeta"); return 0; }
                for (int k = 0; k < NFILES; k++) if (fsize[k]) {
                    p_file(p, "TMP_", xfolder, k);
                    fd_[k] = sceIoOpen(p, PSP_O_WRONLY | PSP_O_CREAT | PSP_O_TRUNC, 0777);
                    if (fd_[k] < 0) return 0;
                }
                begun = 1; t0 = last = now; send_ack(s, 0, got_); lack = now;
            } else if (xr.type == XT_DATA && begun) {
                dirty++;
                if (xr.seq < base || xr.seq >= base + WIN || xr.seq >= total || got_[xr.seq % WIN]) continue;
                int k = which(xr.seq); u32 n = clen(xr.seq, k);
                if (xr.len != n || crc_add(0xFFFFFFFFu, xr.d, n) != xr.crc) continue;
                sceIoLseek32(fd_[k], (xr.seq - ffirst[k]) * CH, PSP_SEEK_SET);
                if (sceIoWrite(fd_[k], xr.d, n) != (int)n) { logf("recibo: no se puede escribir (sin sitio?)"); return 0; }
                got_[xr.seq % WIN] = 1; last = now;
                while (base < total && got_[base % WIN]) { got_[base % WIN] = 0; base++; }
            }
        }
        if (begun && (dirty >= 6 || (dirty && !any) || now - lack > 30000)) { send_ack(s, base, got_); lack = now; dirty = 0; }
        if (begun) g_x_cur = (u32)((u64)g_x_total * base / total);
        if (begun && base == total) break;
        if (now - last > 10000000) { logf("recibo: sin datos"); return 0; }
        if (!any) sceKernelDelayThread(1000);
    }
    if (g_x_stop || base != total || !begun) return 0;
    for (int i = 0; i < 8; i++) { send_ack(s, total, got_); sceKernelDelayThread(20000); }   // por si se pierde el último
    for (int k = 0; k < NFILES; k++) if (fd_[k] >= 0) { sceIoClose(fd_[k]); fd_[k] = -1; }
    char t[FP_NAME + 8]; (void)t;
    u32 fp = compute_in("TMP_", xfolder);
    u32 ms = (sceKernelGetSystemTimeLow() - t0) / 1000 + 1;
    logf("recibo: %d bytes en %d ms, huella %08x (esperada %08x)", g_x_total, ms, fp, xfp);
    if (fp != xfp) return 0;
    return commit(xfolder, fp, g_x_total);
}
static int xfer_thread(SceSize a, void *arg) {
    u8 mac[6];
    for (int k = 0; k < NFILES; k++) fd_[k] = -1;
    sceWlanGetEtherAddr(mac);
    int s = sceNetAdhocPdpCreate(mac, XPORT, 0x20000, 0), ok = 0;
    if (s >= 0) ok = xsend ? do_send(s) : do_recv(s);
    else logf("envio: sin socket %08x", s);
    for (int k = 0; k < NFILES; k++) if (fd_[k] >= 0) sceIoClose(fd_[k]);
    if (s >= 0) sceNetAdhocPdpDelete(s, 0);
    if (!xsend && !ok) { if (exists("TMP_", xfolder)) rm_dir("TMP_", xfolder); }
    fp_reset();
    g_x_ok = ok; g_x_done = 1; g_x_busy = 0;
    return sceKernelExitDeleteThread(0);
}
int xfer_start(int send, int id, const char *folder, u32 fp) {
    if (g_x_busy || g_net_state != NET_READY || !name_ok(folder) || strlen(folder) > 40 || (folder[0] != 'Z' && folder[0] != 'z')) return 0;
    g_x_busy = 1; g_x_stop = 0; g_x_ok = 0; g_x_done = 0; g_x_cur = 0; g_x_total = 0;
    xsend = send; xid = (u8)id; xfp = fp;
    strncpy(xfolder, folder, FP_NAME);
    int th = sceKernelCreateThread("rbmulti_xfer", xfer_thread, 0x28, 0x4000, 0, 0);
    if (th < 0 || sceKernelStartThread(th, 0, 0) < 0) { g_x_busy = 0; return 0; }
    return 1;
}

// ---- puerta a rbcustoms (hook.S de rbcustoms): que vuelva a leer una carpeta ----
int call16(void *fn, void *self, int a1, int a2, int a3, int t0, int t1, int t2, float f12, float f13);
static u32 api(void) {
    u32 ins = R32(0x08A2E7C4);
    if ((ins >> 26) != 3) return 0;
    u32 t = 0x08000000u | ((ins & 0x03FFFFFFu) << 2);
    if (t < 0x08C00000u || t >= 0x0C000000u || R32(t - 8) != 0x41434252u) return 0;
    return R32(t - 4);
}
int customs_ready(void) { return api() != 0; }
int customs_refresh(const char *folder) {      // hilo del juego. 1 = lista, 2 = apuntada, 0 = no
    u32 f = api();
    return f ? call16((void *)f, (void *)folder, 0, 0, 0, 0, 0, 0, 0, 0) : 0;
}
'''
c = c.replace('''static u32 compute(const char *f) {
    char path[192];''', '''static u32 compute_in(const char *pre, const char *f) {
    char path[192];''')
c = c.replace('mini_snprintf(path, sizeof(path), MUSIC "%s/%s.rbu", f, f);', 'mini_snprintf(path, sizeof(path), MUSIC "%s%s/%s.rbu", pre, f, f);')
c = c.replace('mini_snprintf(path, sizeof(path), MUSIC "%s/%s.ATM", f, f);', 'mini_snprintf(path, sizeof(path), MUSIC "%s%s/%s.ATM", pre, f, f);')
# el hilo de red y el de envío calculan huellas a la vez: memoria propia en la pila para cada uno
c = c.replace('    char path[192]; u32 c = 0xFFFFFFFFu; int n;\n', '    char path[192]; u8 buf[1024]; u32 c = 0xFFFFFFFFu; int n;\n')
c = c.replace('static void apply_tick(void);\n', '')
c = c.replace('void fp_tick(void) {', 'static u32 compute(const char *f) { return compute_in("", f); }\nstatic void apply_tick(void);\nvoid fp_tick(void) {')
c = c.replace('    if (done_rev == want_rev || !want[0]) return;\n', '    apply_tick();\n    if (done_rev == want_rev || !want[0]) return;\n')
c = c.replace('    char t[FP_NAME + 8]; (void)t;\n', '')
out.append(('src/custom.c', c))

out.append(sub('src/common.h', ('void xfer_test(int send, int drop, const char *folder);\n', '''// canciones recibidas del anfitrión
#define RECV_MAX 32
typedef struct { char folder[FP_NAME], title[FP_NAME], artist[FP_NAME]; u32 fp, size; u8 had_own, keep, pad[2]; } Recv;
extern Recv g_recv[RECV_MAX], g_recv_done[RECV_MAX];
extern volatile int g_recv_n, g_recv_done_n, g_recv_apply, g_recv_fail;   // apply = 1: aplicar lo elegido (hilo de red)
void recv_boot(void);
// envío
extern volatile int g_x_busy, g_x_stop, g_x_ok, g_x_done;
extern volatile u32 g_x_cur, g_x_total;
extern int g_x_drop;
int xfer_start(int send, int id, const char *folder, u32 fp);
int customs_ready(void);
int customs_refresh(const char *folder);
''')))
out.append(sub('src/main.c', ('    if (hooks_install()', '    recv_boot();\n    if (hooks_install()')))
out.append(sub('src/net.c', ('sceKernelCreateThread("rbmulti_net", net_thread, 0x18, 0x2000, 0, 0)', 'sceKernelCreateThread("rbmulti_net", net_thread, 0x18, 0x4000, 0, 0)')))

out.append(sub('src/mp.c',
('PH_PAUSE, PH_END\n};', 'PH_PAUSE, PH_END, PH_KEEP\n};'),
('    u32 fp; char folder[FP_NAME]; ', '    u8 x_id, x_state, x_pad[2];          // envío de la canción: nº (anfitrión; el invitado lo repite) y estado del invitado\n    u32 fp; char folder[FP_NAME]; '),
('static char my_folder[FP_NAME]; static u32 my_fp;', '''static char my_folder[FP_NAME]; static u32 my_fp;
static char load_folder[FP_NAME]; static int load_custom;   // la que se carga (para rbcustoms)
enum { XS_NONE, XS_ASK, XS_RECV, XS_DONE, XS_FAIL };         // invitado
static u8 x_id, x_seq, x_state;                              // x_id ≠ 0: hay envío (anfitrión: el mío; invitado: el que atiendo)
static int x_started;
static void x_cancel(void) { if (g_x_busy) g_x_stop = 1; if (role == ROLE_HOST) x_id = 0; x_started = 0; }'''),
('    p.fp = my_fp;', '    p.x_id = x_id; p.x_state = x_state;\n    p.fp = my_fp;'),
# salir
('    if (game_ptr() && ui_stack_has("HUD")) restore_later = 1;', '    x_cancel(); x_id = 0; x_state = XS_NONE;\n    if (game_ptr() && ui_stack_has("HUD")) restore_later = 1;'),
('    net_request(0);\n}\n\nstatic void help_reset(void);', '''    net_request(0);
    if (g_recv_n && ui_stack_has("QuickPlaySelect") && !ui_stack_has("HUD")) { phase = PH_KEEP; keep_stage = 0; g_block_input = 1; keep_t = 0; }
}

static void help_reset(void);'''),
('static void leave(const char *why) {', '''static int keep_stage, keep_t, keep_sel;     // pantalla «CANCIONES RECIBIDAS»
static void leave(const char *why) {'''),
('    host_mask = 0x0C;\n    night_songs', '    host_mask = 0x0C; x_id = 0; x_state = XS_NONE; x_started = 0;\n    night_songs'),
('static void begin_load(void) {\n', '''static void begin_load(void) {
    memcpy(load_folder, my_folder, FP_NAME); load_custom = my_fp > FP_NONE;
'''),
# antes de cargar: que el juego del invitado conozca la canción
('        if (!song_short_name(song_hash)) {      // no la tengo', '''        if (load_custom && role == ROLE_CLIENT) { int r = customs_refresh(load_folder); logf("mp: rbcustoms %s = %d", load_folder, r); }
        if (!song_short_name(song_hash)) {      // no la tengo'''),
# reparto: lógica
('        if (cursor >= nrows) cursor = 0;\n        if (pressed & PSP_CTRL_UP) cursor = (cursor + nrows - 1)', '''        if (cursor >= nrows) cursor = 0;
        if (x_tick(&pressed)) { draw_setup(); draw_xask(); break; }
        if (pressed & PSP_CTRL_UP) cursor = (cursor + nrows - 1)'''),
('            if (pressed & PSP_CTRL_CIRCLE) { phase = PH_PICK; break; }\n            if ((pressed & PSP_CTRL_CROSS) && cursor == SETUP_GO && setup_can_go()) {', '''            if (pressed & PSP_CTRL_CIRCLE) { phase = PH_PICK; break; }
            if ((pressed & PSP_CTRL_CROSS) && cursor == SETUP_GO && x_can_send()) {
                if (!++x_seq) x_seq = 1;
                x_id = x_seq; x_started = 0; x_t = 0;
                logf("mp: ofrezco %s (envio %d)", my_folder, x_id);
                draw_setup(); break;
            }
            if ((pressed & PSP_CTRL_CROSS) && cursor == SETUP_GO && setup_can_go()) {'''),
('static void draw_setup(void) {\n', r'''static int x_can_send(void) { int c = song_check(); return !x_id && !g_x_busy && (c == SONG_MISSING || c == SONG_DIFF) && my_fp > FP_NONE; }
static int x_t;
// Envío en el reparto. Devuelve 1 si la pantalla la ocupa la pregunta del invitado.
static int x_tick(u32 *pressed) {
    if (role == ROLE_HOST) {
        if (!x_id) return 0;
        x_t++;
        int mine = peer_valid && peer.x_id == x_id;
        if (mine && peer.x_state == XS_RECV && !x_started) x_started = xfer_start(1, x_id, my_folder, my_fp);
        if (*pressed & PSP_CTRL_CIRCLE) { *pressed = 0; x_cancel(); set_toast("Envío cancelado"); return 0; }
        if (mine && peer.x_state == XS_DONE) { x_cancel(); set_toast("¡Canción enviada!"); }
        else if (mine && peer.x_state == XS_FAIL) { x_cancel(); set_toast("No se ha podido enviar la canción"); }
        else if (x_started && g_x_done && !g_x_ok && !g_x_busy) { x_cancel(); set_toast("No se ha podido enviar la canción"); }
        return 0;
    }
    if (!peer_valid) return 0;
    if (x_id != peer.x_id) {                       // el anfitrión empieza otro, o lo ha cancelado
        if (g_x_busy) { g_x_stop = 1; return 0; }
        if (!peer.x_id) { if (x_state == XS_RECV || x_state == XS_ASK) set_toast("Envío cancelado"); x_id = 0; if (x_state != XS_DONE) x_state = XS_NONE; return 0; }
        int c = song_check();
        if (c == SONG_CHECKING) return 0;
        x_id = peer.x_id; x_started = 0; x_state = XS_FAIL;
        if (!customs_ready()) set_toast("Actualiza el plugin rbcustoms para recibirla");
        else if (g_recv_n >= RECV_MAX) set_toast("Demasiadas canciones recibidas: revisa la lista");
        else if (c == SONG_DIFF) x_state = XS_ASK;
        else if (c == SONG_MISSING) x_state = XS_RECV;
    }
    if (x_id && x_state == XS_RECV) {
        if (*pressed & PSP_CTRL_CIRCLE) { *pressed = 0; g_x_stop = 1; x_state = XS_FAIL; set_toast("Envío cancelado"); return 0; }
        if (!x_started) { x_started = xfer_start(0, x_id, my_folder, peer.fp); if (!x_started && !g_x_busy) { x_state = XS_FAIL; set_toast("No se puede recibir la canción"); } }
        else if (g_x_done && !g_x_busy) {
            if (g_x_ok) { x_state = XS_DONE; customs_refresh(my_folder); set_toast("¡Canción recibida!"); }
            else { x_state = XS_FAIL; set_toast("No se ha podido recibir la canción"); }
        }
    }
    return x_id && x_state == XS_ASK;
}
static void draw_xask(void) {
    panel(76, 62, 328, 148, "VERSIÓN DISTINTA");
    const char *t = song_text_by_hash(song_hash, 0);
    rb_textc(240, 92, 0xFFFFFFFF, t ? t : song_name);
    ui_textc(240, 118, C_DIM, "La tuya no es igual que la del anfitrión.");
    ui_textc(240, 136, C_TEXT, "Usarás la suya solo en esta sesión.");
    ui_textc(240, 154, C_OK, "La tuya se queda como está.");
    help(92, 190, "× Vale   ○ No, gracias");
    if (g_pad.pressed & PSP_CTRL_CROSS) x_state = XS_RECV;
    else if (g_pad.pressed & PSP_CTRL_CIRCLE) x_state = XS_FAIL;
}
static int x_bar(void) { return x_id && (role == ROLE_HOST ? 1 : x_state == XS_RECV); }
static void draw_xbar(void) {                      // ocupa el sitio del aviso y del botón
    char b[64];
    int host = role == ROLE_HOST;
    u32 tot = g_x_total, cur = g_x_cur;
    int pm = (x_started && tot > 1000) ? (int)(cur / (tot / 1000)) : 0;
    if (pm > 1000) pm = 1000;
    ui_rect(0, 224, 480, 48, 0xF0100A14);
    ui_text(110, 225, C_GOLD, !x_started ? (host ? "Esperando a tu compañero…" : "Preparando…") : host ? "Enviando la canción…" : "Recibiendo la canción…");
    if (tot) {
        u32 a = cur / 104858, c = tot / 104858;    // décimas de MB
        mini_snprintf(b, sizeof(b), "%d,%d de %d,%d MB", a / 10, a % 10, c / 10, c % 10);
        ui_text(370 - ui_text_w(b), 225, C_DIM, b);
    }
    ui_rect(109, 241, 262, 14, 0xFFE0D8DC); ui_rect(110, 242, 260, 12, 0xFF2A232D);
    ui_grad(110, 242, 260 * pm / 1000, 12, 0xFF40C8F8, 0xFF1880C0);
    mini_snprintf(b, sizeof(b), "%d %%", pm / 10);
    rb_textc(240, 240, 0xFFFFFFFF, b);
    ui_text(110, 256, C_DIM, "Mientras, podéis elegir instrumentos");
    rb_text(12, 240, 0xFFD0D0D0, "○ Cancelar");
}
static void draw_setup(void) {
'''),
('    if (info) ui_textc(240, 226, ic, info);', '    if (x_bar()) { draw_xbar(); return; }\n    if (info) ui_textc(240, 226, ic, info);'),
('sel = host && cursor == SETUP_GO, ok = host && setup_can_go();', 'sel = host && cursor == SETUP_GO, snd = host && x_can_send(), ok = snd || (host && setup_can_go());'),
('!host ? "ESPERANDO AL ANFITRIÓN" : "¡A TOCAR!";', '!host ? "ESPERANDO AL ANFITRIÓN" : snd ? "ENVIAR CANCIÓN" : "¡A TOCAR!";'),
('info = host ? "Tu compañero no tiene esta canción" : "No tienes esta canción";', 'info = host ? "Tu compañero no tiene esta canción" : "No tienes esta canción: te la puede enviar el anfitrión";'),
# PH_KEEP
('    case PH_OFF:\n        if (restore_later', '    case PH_KEEP:\n        keep_tick(pressed);\n        break;\n\n    case PH_OFF:\n        if (g_recv_n && top_is("MainMenu")) { phase = PH_KEEP; keep_stage = 0; keep_t = 0; g_block_input = 1; break; }\n        if (restore_later'),
('// ---- lógica por fotograma ----\nstatic void do_cmd', r'''// ---- canciones recibidas: quedárselas o borrarlas (siempre en el menú principal) ----
static const char *keep_label(Recv *r) { return r->had_own ? (r->keep ? "SUSTITUIR LA MÍA" : "DEJAR LA MÍA") : (r->keep ? "QUEDÁRMELA" : "BORRAR"); }
static void keep_tick(u32 pressed) {
    char b[96];
    g_block_input = 1; keep_t++;
    if (keep_stage == 0) {                       // llegar al menú principal
        if (top_is("MainMenu")) { if (!macro_busy()) { keep_stage = 1; keep_sel = 0; } }
        else if (!macro_busy() && top_is("QuickPlaySelect")) macro_run(mac_back_to_main);
        else if (keep_t > 1200 || ui_stack_has("HUD")) { phase = PH_OFF; g_block_input = 0; }
        return;
    }
    if (keep_stage == 3) {                       // aplicando (hilo de red)
        if (g_recv_apply) { panel(90, 90, 300, 90, "CANCIONES RECIBIDAS"); ui_textc(240, 128, C_TEXT, "Guardando los cambios…"); return; }
        for (int i = 0; i < g_recv_done_n; i++) customs_refresh(g_recv_done[i].folder);
        g_recv_done_n = 0;
        if (g_recv_fail) { keep_stage = 4; } else { phase = PH_OFF; g_block_input = 0; }
        return;
    }
    if (keep_stage == 4) {
        panel(70, 80, 340, 110, "CANCIONES RECIBIDAS");
        ui_textc(240, 112, C_WARN, "Alguna no se ha podido cambiar.");
        ui_textc(240, 132, C_DIM, "No se ha perdido nada: se preguntará otra vez.");
        help(86, 170, "× Vale");
        if (pressed & PSP_CTRL_CROSS) { phase = PH_OFF; g_block_input = 0; keep_later = 1; }
        return;
    }
    int n = g_recv_n, repl = 0;
    if (n <= 0) { phase = PH_OFF; g_block_input = 0; return; }
    for (int i = 0; i < n; i++) if (g_recv[i].had_own && g_recv[i].keep) repl++;
    if (keep_stage == 2) {
        panel(70, 76, 340, 120, "¿SUSTITUIR LA TUYA?");
        mini_snprintf(b, sizeof(b), repl == 1 ? "Tu versión de 1 canción se borrará" : "Tus versiones de %d canciones se borrarán", repl);
        ui_textc(240, 108, C_WARN, b);
        ui_textc(240, 126, C_WARN, "y no se podrá recuperar.");
        help(86, 176, "× Sí, sustituir   ○ Volver");
        if (pressed & PSP_CTRL_CIRCLE) keep_stage = 1;
        else if (pressed & PSP_CTRL_CROSS) { keep_stage = 3; g_recv_apply = 1; }
        return;
    }
    if (pressed & PSP_CTRL_UP) keep_sel = (keep_sel + n) % (n + 1);
    if (pressed & PSP_CTRL_DOWN) keep_sel = (keep_sel + 1) % (n + 1);
    if (keep_sel < n && (pressed & (PSP_CTRL_LEFT | PSP_CTRL_RIGHT | PSP_CTRL_CROSS))) g_recv[keep_sel].keep ^= 1;
    else if (keep_sel == n && (pressed & PSP_CTRL_CROSS)) {
        if (repl) keep_stage = 2; else { keep_stage = 3; g_recv_apply = 1; }
        return;
    }
    if (pressed & PSP_CTRL_START) keep_sel = n;
    panel(40, 26, 400, 228, "CANCIONES RECIBIDAS");
    ui_textc(240, 50, C_GOLD, "¿Cuáles quieres quedarte?");
    int first = keep_sel - 2; if (first > n - 4) first = n - 4; if (first < 0) first = 0;
    for (int r = 0; r < 4 && first + r < n; r++) {
        Recv *q = &g_recv[first + r]; int y = 70 + r * 34;
        if (first + r == keep_sel) rb_sel(52, y - 2, 376, 32);
        rb_text(62, y - 1, C_TEXT, q->title[0] ? q->title : q->folder);
        mini_snprintf(b, sizeof(b), "%s · %d MB%s", q->artist, (q->size + 524288) / 1048576, q->had_own ? " · Ya tenías otra" : "");
        ui_text(62, y + 13, C_DIM, b);
        ui_rect(308, y + 5, 112, 18, q->keep ? (q->had_own ? 0xFF104080 : 0xFF1E6A1E) : 0xFF20205A);
        ui_textc(364, y + 6, 0xFFFFFFFF, keep_label(q));
    }
    if (n > 4) { mini_snprintf(b, sizeof(b), "%d / %d", keep_sel < n ? keep_sel + 1 : n, n); ui_text(428 - ui_text_w(b), 50, C_DIM, b); }
    int s = keep_sel == n;
    ui_rect(168, 208, 144, 20, s ? 0xFFFFFFFF : C_GOLD); ui_grad(170, 210, 140, 16, 0xFF2020C0, 0xFF080870);
    rb_textc(240, 210, 0xFFFFFFFF, "ACEPTAR");
    help(56, 240, "▲▼ Elegir  ◄►/× Cambiar  START Ir a aceptar");
}

// ---- lógica por fotograma ----
static void do_cmd'''),
('    case 30: xfer_test(g_dbg.arg[0], g_dbg.arg[1], my_folder); break;                      // pruebas: enviar (1) / recibir (0) el audio\n', '    case 30: g_x_drop = g_dbg.arg[0]; break;                                               // pruebas: perder 1 de cada N trozos al enviar\n    case 31: if (g_x_busy) g_x_stop = 1; break;                                            // pruebas: cortar el envío\n'),
))
f, t = out[-1]
t = t.replace('static int keep_stage, keep_t, keep_sel; ', 'static int keep_stage, keep_t, keep_sel, keep_later; ')
t = t.replace('if (g_recv_n && top_is("MainMenu")) {', 'if (g_recv_n && !keep_later && top_is("MainMenu")) {')
t = t.replace('static const Step mac_back_to_main[];', '')
out[-1] = (f, t)
for f, t in out:
    open(f, 'w', encoding='utf-8', newline='').write(t)
print('ok')
