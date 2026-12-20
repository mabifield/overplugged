// Rock Band Unplugged EUR (ULES01243) — rbcustoms: canciones personalizadas.
//
// FASE 1: registrar las carpetas MUSIC/Z<NOMBRE>/ en la lista de canciones del juego.
//
// Cómo (ver customs/DISEÑO.md):
//  * El juego recorre la tabla de canciones (jukebox, *(0x08c0b8dc), entradas de 0x114 B) llamando a
//    FUN_089f191c(entrada+0x14) para validar cada DLC. Enganchamos esa llamada y, en la PRIMERA entrada
//    del recorrido, añadimos al final de la tabla una entrada por custom (copia de la última DLC como
//    plantilla). El bucle relee el nº de canciones en cada vuelta, así que también valida las nuestras.
//  * Id de canción = CRC32(NOMBRE EN MAYÚSCULAS), igual que el escáner de DLC del juego (FUN_089f1b30).
//  * Tamaño esperado del .ATM (entrada+0x10c) = tamaño real: así pasa la validación sin parchear código.
//  * Textos: la LocalStringTable de la jukebox tiene TRES tablas paralelas por idioma ([L], [L+0xc],
//    [L+0x18]) y un nº común (+0x94). Las tres están en el montón propio de la jukebox (mspace 0x08b5c6c4,
//    activo solo si 0x08b50850 != 0). Pedimos tablas nuevas más grandes a ESE montón con la función del
//    propio juego y liberamos las viejas: cuando el juego las libere después, todo es legítimo.
//    (UnpluggedDeluxe escribe detrás del final de la tabla y pisa la cabecera del bloque siguiente.)
//
// Seguridad: cada dirección del juego se comprueba antes de tocarla; ante cualquier duda, no se toca
// nada y se apunta en ms0:/PSP/PLUGINS/rbcustoms/log.txt.
#include <pspkernel.h>
#include <pspiofilemgr.h>

PSP_MODULE_INFO("rbcustoms", 0, 0, 1);

#define VERSION "0.7 (fin sin paron)"
#define DIR     "ms0:/PSP/PLUGINS/rbcustoms/"
#define LOGPATH DIR "log.txt"
#define MUSIC   "ms0:/PSP/GAME/ULES01243/MUSIC/"




// ---- direcciones del juego (EUR ULES01243, verificadas 2026-11-22) ----
#define CALL_VERIFY_LIST  0x08a2e7c4u   // jal FUN_089f191c en el bucle al entrar en la lista
#define CALL_VERIFY_BOOT  0x08a2d920u   // jal FUN_089f191c tras crear la jukebox
#define FUN_VERIFY        0x089f191cu
#define PTR_JUKEBOX       0x08c0b8dcu   // -> objeto jukebox
#define JB_COUNT          0x30
#define JB_FIRST          0x20          // entrada i = jb + 0x20 + i*0x114
#define ENTRY_SIZE        0x114
#define JB_MAX_ENTRIES    299           // hueco físico hasta jb+0x143a4
#define PTR_STRTAB        0x08b5b3acu   // -> LocalStringTable de la jukebox
#define ST_COUNT          0x94
#define LANG_GLOBAL       0x08b88f98u   // 0 EN, 1 FR, 2 GE, 3 IT, 4 SP
#define JB_HEAP_SEL       0x08b50850u   // mspace activo del montón de la jukebox (0 = inactivo)
#define JB_MSPACE         0x08b5c6c4u
#define JB_ARENA_LO       0x08b5c6fcu
#define JB_ARENA_HI       (0x08b5c6fcu + 0x40000u)
#define FUN_MSPACE_MALLOC 0x089c2f8cu   // (mspace, tamaño)
#define FUN_JB_FREE       0x089c25a8u   // (ptr), usa el mspace de 0x08b50850

// campos de la entrada de canción
#define E_ID      0x14
#define E_NAME1   0x18
#define E_NAME2   0x1c
#define E_FLAGS   0x20
#define E_TITLE   0x24
#define E_ARTIST  0x28
#define E_ALBUM   0x2c
#define E_ALPHA   0x30
#define E_DIFF    0x34
#define E_GENRE   0x38
#define E_ERA     0x3c
#define E_YEAR    0xbc
#define E_TDIFF   0xcc          // batería, guitarra, bajo, voz, banda
#define E_ATMSIZE 0x10c
#define FLAG_DLC  0x80
#define FLAG_OK   0x40

// índices del diccionario (iguales en USA y EUR)
#define DICT_DIFF  359
#define DICT_ERA   366
#define DICT_GENRE 371
#define DICT_123   423
#define DICT_A     450

#define JAL(a) (0x0C000000u | (((u32)(a) & 0x0FFFFFFFu) >> 2))
#define RD(a)  (*(volatile u32 *)(a))

// ---------------------------------------------------------------------------------------
//  utilidades sin libc
// ---------------------------------------------------------------------------------------
void _exit(int c) { for (;;) sceKernelSleepThread(); }
static int slen(const char *s) { int n = 0; while (s[n]) n++; return n; }
static char *sput(char *d, const char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
static char *sdec(char *d, int v) {
    char t[12]; int n = 0; unsigned u = v < 0 ? -v : v;
    if (v < 0) *d++ = '-';
    do { t[n++] = '0' + u % 10; u /= 10; } while (u);
    while (n) *d++ = t[--n];
    *d = 0; return d;
}
static char *shex(char *d, u32 v) {
    *d++ = '0'; *d++ = 'x';
    for (int i = 7; i >= 0; i--) { int n = (v >> (i * 4)) & 15; *d++ = n < 10 ? '0' + n : 'a' + n - 10; }
    *d = 0; return d;
}
static void mcpy(void *d, const void *s, int n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; }
static void mset(void *d, int v, int n) { u8 *a = d; while (n--) *a++ = (u8)v; }
static int up(int c) { return (c >= 'a' && c <= 'z') ? c - 32 : c; }
static int lo(int c) { return (c >= 'A' && c <= 'Z') ? c + 32 : c; }

static void logs(const char *s) {
    SceUID fd = sceIoOpen(LOGPATH, PSP_O_WRONLY | PSP_O_CREAT | PSP_O_APPEND, 0777);
    if (fd >= 0) { sceIoWrite(fd, s, slen(s)); sceIoClose(fd); }
}
static void logv(const char *a, int v, const char *b) {   // "a<v>b\n"
    char line[200]; char *q = sput(line, a); q = sdec(q, v); q = sput(q, b ? b : ""); sput(q, "\n"); logs(line);
}
static void logx(const char *a, u32 v) {
    char line[160]; char *q = sput(line, a); q = shex(q, v); sput(q, "\n"); logs(line);
}

static u32 crc_tab[256];
static void crc_init(void) {
    for (u32 i = 0; i < 256; i++) {
        u32 c = i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        crc_tab[i] = c;
    }
}
static u32 crc32_raw(const u8 *p, int n) {
    u32 c = 0xFFFFFFFFu;
    while (n--) c = crc_tab[(c ^ *p++) & 0xFF] ^ (c >> 8);
    return ~c;
}
static u32 crc32_upper(const char *s) {
    u32 c = 0xFFFFFFFFu;
    while (*s) c = crc_tab[(c ^ (u8)up(*s++)) & 0xFF] ^ (c >> 8);
    return ~c;
}

// Los títulos y artistas de la lista se pintan en UTF-8 (verificado: "California Über Alles" y
// "MÖTLEY CRÜE" salen bien y un texto en Latin-1 pierde las letras acentuadas).
// Copiamos el UTF-8 tal cual, sin cortar un carácter por la mitad; lo que la fuente del juego
// seguramente no tenga (fuera de Latin-1) o una secuencia inválida pasa a '?'.
static void utf8_clean(char *dst, const char *src, int max) {
    int n = 0;
    const u8 *s = (const u8 *)src;
    while (*s) {
        if (*s < 0x80) {
            if (n + 1 >= max) break;
            dst[n++] = (char)*s++;
        } else if ((s[0] & 0xE0) == 0xC0 && (s[1] & 0xC0) == 0x80) {
            u32 c = ((s[0] & 0x1F) << 6) | (s[1] & 0x3F);
            if (c < 0x100) {
                if (n + 2 >= max) break;
                dst[n++] = (char)s[0]; dst[n++] = (char)s[1];
            } else {
                if (n + 1 >= max) break;
                dst[n++] = '?';
            }
            s += 2;
        } else {
            if (n + 1 >= max) break;
            dst[n++] = '?';
            s++; while ((*s & 0xC0) == 0x80) s++;
        }
    }
    dst[n] = 0;
}

// ---------------------------------------------------------------------------------------
//  canciones custom encontradas en la memory stick
// ---------------------------------------------------------------------------------------
#define MAX_CUSTOMS 64
#define NAMELEN     48

typedef struct {
    char folder[NAMELEN];      // nombre de carpeta tal cual (ZALMOSTEASY)
    char lower[NAMELEN];       // en minúsculas, para la entrada del juego
    char title[NAMELEN];       // Latin-1
    char artist[NAMELEN];
    char album[NAMELEN];
    u32  id;                   // CRC32(MAYÚSCULAS)
    u32  atm_size;
    u32  atm_crc;              // CRC32 del primer KB del .ATM (el juego lo compara con song+0x324)
    int  rbu_version;
    int  diff, genre, era, initial_track;
    int  dead;                 // se ha borrado de la memory stick
    int  tdiff[5];             // batería, guitarra, bajo, voz, banda
    int  end_tick;             // tick donde acaba el audio (cabecera 120: u32 tick, u32 'FIN1'); 0 = no lo trae
} Custom;

static Custom customs[MAX_CUSTOMS];
static int n_customs = 0;

static int file_size(const char *path) {
    SceIoStat st;
    mset(&st, 0, sizeof st);
    if (sceIoGetstat(path, &st) < 0) return -1;
    return (int)st.st_size;
}

static int clampi(int v, int lo_, int hi_) { return v < lo_ ? lo_ : (v > hi_ ? hi_ : v); }

// Cabecera .rbu v1/v2 (mid2rbu / UnpluggedDeluxe):
//   int version; char name[48]; char artist[48]; int difficulty, genre, era, initial_track;
//   u32 track_diffs (4 bits: batería, guitarra, bajo, voz, banda); char reserved[124]
static int read_rbu_header(const char *folder, Custom *c) {
    char path[256]; char *q = sput(path, MUSIC); q = sput(q, folder); q = sput(q, "/"); q = sput(q, folder);
    sput(q, ".rbu");
    SceUID fd = sceIoOpen(path, PSP_O_RDONLY, 0);
    if (fd < 0) return -1;
    u8 h[244];
    int r = sceIoRead(fd, h, sizeof h);
    sceIoClose(fd);
    if (r != (int)sizeof h) return -2;
    int *iv = (int *)h;
    c->rbu_version = iv[0];
    char tmp[NAMELEN];
    mcpy(tmp, h + 4, NAMELEN); tmp[NAMELEN - 1] = 0; utf8_clean(c->title, tmp, NAMELEN);
    mcpy(tmp, h + 52, NAMELEN); tmp[NAMELEN - 1] = 0; utf8_clean(c->artist, tmp, NAMELEN);
    int *f = (int *)(h + 100);
    c->diff = clampi(f[0], 0, 6);
    c->genre = clampi(f[1], 0, 19);
    c->era = clampi(f[2], 0, 4);
    c->initial_track = clampi(f[3], 0, 3);
    u32 td = *(u32 *)(h + 116);
    for (int k = 0; k < 5; k++) c->tdiff[k] = clampi((td >> (4 * k)) & 15, 0, 6);
    u32 fin = *(u32 *)(h + 120), magia = *(u32 *)(h + 124);
    c->end_tick = (magia == 0x314E4946u && fin > 0 && fin < 0x01000000u) ? (int)fin : 0;
    return 0;
}

// Lee una carpeta en *c. 1 = bien; 0 = no es una custom utilizable.
static int read_custom(const char *nm, Custom *c) {
    int len = slen(nm);
    if (up(nm[0]) != 'Z' || len >= NAMELEN - 1) return 0;
    mset(c, 0, sizeof *c);
    for (int i = 0; i <= len; i++) c->lower[i] = (char)lo(nm[i]);
    mcpy(c->folder, nm, len + 1);        // nombre real: si no está en mayúsculas el juego no la encuentra igual
    if (read_rbu_header(c->folder, c) < 0) { char b[160]; sput(sput(b, "  saltada (sin .rbu legible): "), nm); logs(b); logs("\n"); return 0; }
    char ap[256]; char *q = sput(ap, MUSIC); q = sput(q, c->folder); q = sput(q, "/"); q = sput(q, c->folder); sput(q, ".ATM");
    int sz = file_size(ap);
    if (sz <= 0x38) { char b[160]; sput(sput(b, "  saltada (sin .ATM): "), nm); logs(b); logs("\n"); return 0; }
    c->atm_size = (u32)sz;
    static u8 kb[1024];
    SceUID af = sceIoOpen(ap, PSP_O_RDONLY, 0);
    int got = af >= 0 ? sceIoRead(af, kb, sizeof kb) : -1;
    if (af >= 0) sceIoClose(af);
    if (got != (int)sizeof kb) { char b[160]; sput(sput(b, "  saltada (.ATM ilegible): "), nm); logs(b); logs("\n"); return 0; }
    c->atm_crc = crc32_raw(kb, sizeof kb);
    c->id = crc32_upper(c->folder);
    sput(c->album, "Custom");
    char b[256]; q = sput(b, "  custom: "); q = sput(q, c->folder); q = sput(q, " -> \""); q = sput(q, c->title);
    q = sput(q, "\" / \""); q = sput(q, c->artist); q = sput(q, "\" id="); q = shex(q, c->id);
    q = sput(q, " atm="); q = sdec(q, sz); q = sput(q, " rbu v"); q = sdec(q, c->rbu_version); sput(q, "\n");
    logs(b);
    return 1;
}

static void discover_customs(void) {
    SceUID d = sceIoDopen(MUSIC);
    if (d < 0) { logx("ERROR: no se puede abrir MUSIC: ", d); return; }
    SceIoDirent de;
    mset(&de, 0, sizeof de);
    while (n_customs < MAX_CUSTOMS && sceIoDread(d, &de) > 0) {
        if (FIO_S_ISDIR(de.d_stat.st_mode) && read_custom(de.d_name, &customs[n_customs])) n_customs++;
        mset(&de, 0, sizeof de);
    }
    sceIoDclose(d);
    logv("canciones custom encontradas: ", n_customs, 0);
}

// ---------------------------------------------------------------------------------------
//  textos: ampliar la LocalStringTable de la jukebox en su propio montón
// ---------------------------------------------------------------------------------------
typedef void *(*mspace_malloc_t)(u32 mspace, u32 size);
typedef void (*jb_free_t)(void *p);

static int in_arena(u32 p, u32 size) { return p >= JB_ARENA_LO && p + size <= JB_ARENA_HI; }

// Devuelve el índice del primer texto añadido, o -1 si no se pudo (y no toca nada).
static int extend_strings(int add, const char **texts) {
    u32 st = RD(PTR_STRTAB);
    u32 lang = RD(LANG_GLOBAL);
    if (lang > 4) { logv("textos: idioma raro ", lang, 0); return -1; }
    if (!in_arena(st, 0xcc)) { logx("textos: tabla fuera del montón: ", st); return -1; }
    u32 count = RD(st + ST_COUNT);
    if (count < 300 || count > 4000) { logv("textos: nº de textos raro ", count, 0); return -1; }
    u32 *slot[3] = { (u32 *)(st + 4 * lang), (u32 *)(st + 0x30 + 4 * lang), (u32 *)(st + 0x60 + 4 * lang) };
    for (int k = 0; k < 3; k++)
        if (!in_arena(*slot[k], count * 4)) { logx("textos: tabla paralela fuera del montón: ", *slot[k]); return -1; }
    // ¿ya ampliada en esta carga? (mismo puntero de texto en la última posición)
    const char **cur = (const char **)*slot[0];
    if (count >= (u32)add && cur[count - add] == texts[0]) return (int)(count - add);

    u32 newcount = count + add;
    u32 saved = RD(JB_HEAP_SEL);
    *(volatile u32 *)JB_HEAP_SEL = JB_MSPACE;
    mspace_malloc_t mm = (mspace_malloc_t)FUN_MSPACE_MALLOC;
    jb_free_t jf = (jb_free_t)FUN_JB_FREE;
    u32 nw[3] = {0, 0, 0};
    int ok = 1;
    for (int k = 0; k < 3; k++) {
        nw[k] = (u32)mm(JB_MSPACE, newcount * 4);
        if (!nw[k] || !in_arena(nw[k], newcount * 4)) { ok = 0; break; }
    }
    if (!ok) {
        for (int k = 0; k < 3; k++) if (nw[k] && in_arena(nw[k], 4)) jf((void *)nw[k]);
        *(volatile u32 *)JB_HEAP_SEL = saved;
        logs("textos: el montón de la jukebox no tiene sitio; no se añaden\n");
        return -1;
    }
    for (int k = 0; k < 3; k++) {
        u32 old = *slot[k];
        mcpy((void *)nw[k], (void *)old, count * 4);
        u32 *a = (u32 *)nw[k];
        for (int i = 0; i < add; i++) a[count + i] = (k == 0) ? (u32)texts[i] : 0;
        *slot[k] = nw[k];
        jf((void *)old);
    }
    *(volatile u32 *)(st + ST_COUNT) = newcount;
    *(volatile u32 *)JB_HEAP_SEL = saved;
    return (int)count;
}

// ---------------------------------------------------------------------------------------
//  inyección en la tabla de canciones
// ---------------------------------------------------------------------------------------
static const char *texts[MAX_CUSTOMS * 3];
static int injections = 0;

static void fill_entry(u32 e, Custom *c) {
    int ch = up((u8)c->title[0]);
    *(u32 *)(e + E_ALPHA) = (ch >= 'A' && ch <= 'Z') ? DICT_A + (ch - 'A') : DICT_123;
    *(u32 *)(e + E_DIFF) = DICT_DIFF + c->diff;
    *(u32 *)(e + E_GENRE) = DICT_GENRE + c->genre;
    *(u32 *)(e + E_ERA) = DICT_ERA + c->era;
    for (int k = 0; k < 5; k++) *(u32 *)(e + E_TDIFF + 4 * k) = c->tdiff[k];
    *(u32 *)(e + E_ATMSIZE) = c->atm_size;
}
static u32 find_entry(u32 jb, u32 id) {
    u32 count = RD(jb + JB_COUNT);
    if (count > JB_MAX_ENTRIES) return 0;
    for (u32 i = 0; i < count; i++) if (RD(jb + JB_FIRST + i * ENTRY_SIZE + E_ID) == id) return jb + JB_FIRST + i * ENTRY_SIZE;
    return 0;
}
// Añade al final de la tabla las customs vivas que todavía no estén.
static void inject(u32 jb) {
    u32 count = RD(jb + JB_COUNT);
    if (count == 0 || count > JB_MAX_ENTRIES) { logv("tabla: nº de canciones raro ", count, 0); return; }
    int idx[MAX_CUSTOMS], n = 0;
    for (int i = 0; i < n_customs; i++) if (!customs[i].dead && !find_entry(jb, customs[i].id)) idx[n++] = i;
    if (n == 0) return;
    u32 last = jb + JB_FIRST + (count - 1) * ENTRY_SIZE;       // plantilla: la última entrada DLC
    if (!(RD(last + E_FLAGS) & FLAG_DLC)) { logs("tabla: la última entrada no es DLC; no hay plantilla\n"); return; }
    int room = JB_MAX_ENTRIES - (int)count;
    if (n > room) n = room;
    if (n <= 0) { logs("tabla: no queda sitio para customs\n"); return; }
    for (int i = 0; i < n; i++) {
        texts[3 * i] = customs[idx[i]].title;
        texts[3 * i + 1] = customs[idx[i]].artist;
        texts[3 * i + 2] = customs[idx[i]].album;
    }
    int base = extend_strings(3 * n, texts);
    if (base < 0) logs("tabla: sin textos propios (se verán como plantilla)\n");
    for (int i = 0; i < n; i++) {
        Custom *c = &customs[idx[i]];
        u32 e = jb + JB_FIRST + (count + i) * ENTRY_SIZE;
        mcpy((void *)e, (void *)last, ENTRY_SIZE);
        *(u32 *)(e + E_ID) = c->id;
        *(u32 *)(e + E_NAME1) = (u32)c->lower;
        *(u32 *)(e + E_NAME2) = (u32)c->lower;
        *(u32 *)(e + E_FLAGS) = RD(last + E_FLAGS) & ~FLAG_OK;   // la validación decide si está disponible
        if (base >= 0) {
            *(u32 *)(e + E_TITLE) = base + 3 * i;
            *(u32 *)(e + E_ARTIST) = base + 3 * i + 1;
            *(u32 *)(e + E_ALBUM) = base + 3 * i + 2;
        }
        fill_entry(e, c);
    }
    *(volatile u32 *)(jb + JB_COUNT) = count + n;
    injections++;
    if (injections <= 40) {
        char b[160]; char *q = sput(b, "inyeccion #"); q = sdec(q, injections); q = sput(q, ": tabla ");
        q = sdec(q, count); q = sput(q, " -> "); q = sdec(q, count + n); q = sput(q, ", textos desde ");
        q = sdec(q, base); q = sput(q, ", idioma "); q = sdec(q, RD(LANG_GLOBAL)); sput(q, "\n"); logs(b);
    }
}

// ---------------------------------------------------------------------------------------
//  gancho de la validación de DLC
// ---------------------------------------------------------------------------------------
typedef int (*verify_t)(u32 *entry14, u32 *out);
static int verify_logged = 0;

int hk_verify(u32 *entry14, u32 *out) {
    u32 jb = RD(PTR_JUKEBOX);
    if (jb && n_customs > 0 && (u32)entry14 == jb + JB_FIRST + E_ID) inject(jb);
    int r = ((verify_t)FUN_VERIFY)(entry14, out);
    // apuntar el resultado de la validación de nuestras canciones (las primeras veces)
    if (verify_logged < 2 * MAX_CUSTOMS) {
        u32 id = entry14[0];
        for (int i = 0; i < n_customs; i++) if (customs[i].id == id) {
            char b[160]; char *q = sput(b, "  validacion "); q = sput(q, customs[i].folder); q = sput(q, ": r=");
            q = sdec(q, r); q = sput(q, " flags="); q = shex(q, entry14[3]);
            sput(q, (entry14[3] & FLAG_OK) ? " (DISPONIBLE)\n" : " (no disponible)\n"); logs(b);
            verify_logged++;
        }
    }
    return r;
}

// ---------------------------------------------------------------------------------------
//  refresco en caliente (lo llama rbmulti desde el hilo del juego: ver hook.S)
// ---------------------------------------------------------------------------------------
#define INST_N   0x08b77848u     // lista de instalados del juego: nº y hashes ordenados
#define INST_H   0x08b7784cu
#define INST_MAX 300
// El orden (con o sin signo) se deduce de la propia lista.
static void install_hash(u32 id) {
    u32 n = RD(INST_N);
    if (n == 0 || n >= INST_MAX) return;
    u32 *h = (u32 *)INST_H;
    int uns = 1, sig = 1;
    for (u32 i = 0; i < n; i++) if (h[i] == id) return;
    for (u32 i = 1; i < n; i++) { if (h[i - 1] > h[i]) uns = 0; if ((int)h[i - 1] > (int)h[i]) sig = 0; }
    if (!uns && !sig) { logs("refresco: lista de instalados en otro orden; no se toca\n"); return; }
    u32 k = n;
    while (k > 0 && (uns ? h[k - 1] > id : (int)h[k - 1] > (int)id)) { h[k] = h[k - 1]; k--; }
    h[k] = id;
    *(volatile u32 *)INST_N = n + 1;
}
// Vuelve a leer MUSIC/<folder>. 1 = disponible en la lista del juego; 2 = apuntada (la lista aún no está cargada);
// 0 = no existe o no se puede usar.
int api_refresh(const char *folder) {
    static Custom tmp;
    u32 id = crc32_upper(folder);
    int i;
    for (i = 0; i < n_customs; i++) if (customs[i].id == id) break;
    int ok = read_custom(folder, &tmp);
    if (ok) {
        if (i == n_customs) { if (n_customs >= MAX_CUSTOMS) { logs("refresco: no caben mas customs\n"); return 0; } n_customs++; }
        mcpy(&customs[i], &tmp, sizeof tmp);      // en su sitio: la tabla del juego apunta a estos textos
    } else if (i < n_customs) customs[i].dead = 1;
    else return 0;
    u32 jb = RD(PTR_JUKEBOX);
    if (jb < 0x08800000u || jb >= 0x0C000000u || (jb & 3)) return ok ? 2 : 0;
    u32 cnt = RD(jb + JB_COUNT);
    if (cnt == 0 || cnt > JB_MAX_ENTRIES) return ok ? 2 : 0;
    if (!(RD(jb + JB_FIRST + (cnt - 1) * ENTRY_SIZE + E_FLAGS) & FLAG_DLC)) return ok ? 2 : 0;   // sin DLC todavía
    if (ok) { install_hash(id); inject(jb); }
    u32 e = find_entry(jb, id);
    if (!e) return 0;
    if (ok) fill_entry(e, &customs[i]);
    *(u32 *)(e + E_FLAGS) &= ~FLAG_OK;
    static u32 out[64]; mset(out, 0, sizeof out);
    if (ok) ((verify_t)FUN_VERIFY)((u32 *)(e + E_ID), out);
    int av = (RD(e + E_FLAGS) & FLAG_OK) != 0;
    char b[160]; char *q = sput(b, "refresco: "); q = sput(q, folder); sput(q, av ? " disponible\n" : " NO disponible\n"); logs(b);
    return av;
}
extern int hk_verify_entry(u32 *, u32 *);

// ---------------------------------------------------------------------------------------
//  FASE 2: partitura propia al arrancar la canción
// ---------------------------------------------------------------------------------------
// Momento: FUN_088ef0d8 guarda la canción recién cargada en 0x08b7d824 y termina con
// `jr t9` (0x088ef17c) hacia BeatMatcher::SetTrack(song+0x19c, pista). Cambiamos ese `jr t9`
// por un salto a hk_song_init (hook.S), que llama a song_init_c y luego sigue a t9.
// Los vectores del chart apuntan dentro de la imagen del BEATMATCH cargada (un bloque que el juego
// libera entero), así que repuntarlos a nuestro montón es seguro: nadie libera nuestros punteros.
#define CALL_SONG_INIT   0x088ef17cu
#define INS_JR_T9        0x03200008u
#define PTR_SONG         0x08b7d824u
#define PTR_TRACKROOT    0x08b7d194u   // -> song+0x268; +0x38 = 4 TrackWatcher
#define PTR_SETLIST      0x08b7b960u   // [i] hash, +0x190 nº, +0x198 actual
#define S_DIFFPTR        0xd4          // **(song+0xd4) = dificultad elegida (0 fácil .. 3 experto)
#define S_GEMINFO        0x104
#define S_TEMPO          0x114
#define S_MEASURE        0x118
#define S_BEAT           0x11c
#define S_BARS           0x1e0
#define S_SOLOS          0x58          // + pista*0xc: {ptr, nº, cap}
#define S_CURTRACK       0x228
#define S_INITTRACK      0x29c
#define S_UIBLK          0x320         // + pista*0x28: +0x8 fin solo, +0x18 nº solos, +0x1c inicio solo
#define S_ATMCRC         0x324

#define HEAP_SIZE (384 * 1024)
#define RBU_HDR   244
static u8 *heap; static u32 heap_off;

static int ram(u32 p) { return p >= 0x08800000u && p < 0x0C000000u && !(p & 3); }
static void *halloc(u32 n) {
    u32 o = (heap_off + 3) & ~3u;
    if (!heap || o + n > HEAP_SIZE) return 0;
    heap_off = o + n;
    return heap + o;
}
static int rdx(SceUID fd, void *p, u32 n) { return n == 0 || sceIoRead(fd, p, n) == (int)n; }
static int rd_section(SceUID fd, u32 elem, u32 maxn, u32 *outp, u32 *outn) {
    u32 n;
    if (!rdx(fd, &n, 4) || n > maxn) return 0;
    void *p = halloc(n * elem + 4);           // +4: nunca un puntero a 0 bytes
    if (!p || !rdx(fd, p, n * elem)) return 0;
    *outp = (u32)p; *outn = n;
    return 1;
}

typedef struct { float ms, dur_ms; int tick, dur_ticks, gems; } Solo;   // 20 B
typedef struct {
    u32 tempo, n_tempo, beat, n_beat, meas, n_meas;
    u32 gem[4], n_gem[4], info[4], bar[4], n_bar[4], solo[4], n_solo[4];
} Chart;

static int load_chart(Custom *c, int diff, Chart *ch) {
    char path[256]; char *q = sput(path, MUSIC); q = sput(q, c->folder); q = sput(q, "/"); q = sput(q, c->folder);
    sput(q, ".rbu");
    SceUID fd = sceIoOpen(path, PSP_O_RDONLY, 0);
    if (fd < 0) return -1;
    int ok = 0;
    heap_off = 0;
    mset(ch, 0, sizeof *ch);
    if (sceIoLseek32(fd, RBU_HDR, PSP_SEEK_SET) != RBU_HDR) goto out;
    if (!rd_section(fd, 12, 4096, &ch->tempo, &ch->n_tempo) || ch->n_tempo == 0) { ok = -2; goto out; }
    if (!rd_section(fd, 8, 16384, &ch->beat, &ch->n_beat)) { ok = -3; goto out; }
    if (!rd_section(fd, 16, 4096, &ch->meas, &ch->n_meas) || ch->n_meas == 0) { ok = -4; goto out; }
    for (int d = 0; d < diff; d++) {                     // saltar dificultades anteriores
        int sz;
        if (!rdx(fd, &sz, 4) || sz < 0 || sz > 4 * 1024 * 1024) { ok = -5; goto out; }
        if (sceIoLseek32(fd, sz, PSP_SEEK_CUR) < 0) { ok = -5; goto out; }
    }
    { int sz; if (!rdx(fd, &sz, 4)) { ok = -6; goto out; } }
    for (int t = 0; t < 4; t++) {
        if (!rd_section(fd, 0x14, 12000, &ch->gem[t], &ch->n_gem[t])) { ok = -7; goto out; }
        u8 *inf = halloc(ch->n_gem[t] + 4);
        if (!inf) { ok = -8; goto out; }
        // TODO fase 3: patrón real de los oficiales (nibble alto baja de 2 en 2, bajo = banderas)
        for (u32 i = 0; i < ch->n_gem[t]; i++) inf[i] = (u8)((0xF - (i % 0x10)) << 4);
        ch->info[t] = (u32)inf;
    }
    for (int t = 0; t < 4; t++)
        if (!rd_section(fd, 16, 4096, &ch->bar[t], &ch->n_bar[t])) { ok = -9; goto out; }
    if (c->rbu_version >= 2)
        for (int t = 0; t < 4; t++)
            if (!rd_section(fd, 20, 3, &ch->solo[t], &ch->n_solo[t])) { ok = -10; goto out; }
    ok = 1;
out:
    sceIoClose(fd);
    return ok;
}

static Custom *current_custom(void) {
    u32 sl = RD(PTR_SETLIST);
    if (!ram(sl)) return 0;
    u32 n = RD(sl + 0x190), cur = RD(sl + 0x198);
    if (n == 0 || n > 100 || cur >= n) return 0;
    u32 id = RD(sl + 4 * cur);
    for (int i = 0; i < n_customs; i++) if (customs[i].id == id) return &customs[i];
    return 0;
}

#define W32(a, v) (*(volatile u32 *)(a) = (u32)(v))
static u32 fbits(float f) { union { float f; u32 u; } x; x.f = f; return x.u; }

static int chart_loads = 0;
static volatile u32 active_song = 0;      // canción custom cargada ahora mismo (0 = ninguna)
static volatile int empty_mask = 0;       // pistas sin gemas en la dificultad cargada
static volatile int active_end = 0;       // tick de fin del audio de la canción cargada (0 = no lo trae)

int song_init_c(u32 beatmatcher, int track) {
    Custom *c = current_custom();
    if (!c) return track;
    u32 s = RD(PTR_SONG);
    if (!ram(s) || beatmatcher != s + 0x19c) { logx("partitura: cancion inesperada ", s); return track; }

    W32(s + S_ATMCRC, c->atm_crc);           // huella del audio: la de NUESTRO .ATM

    // punteros del juego que vamos a tocar: comprobarlos TODOS antes de escribir nada
    u32 dp = RD(s + S_DIFFPTR);
    if (!ram(dp)) { logs("partitura: sin dificultad\n"); return track; }
    int diff = (int)RD(dp);
    if (diff < 0 || diff > 3) { logv("partitura: dificultad rara ", diff, 0); return track; }
    u32 tm = RD(s + S_TEMPO), mm = RD(s + S_MEASURE), bm = RD(s + S_BEAT);
    u32 root = RD(PTR_TRACKROOT);
    u32 giv = RD(s + S_GEMINFO), barv = RD(s + S_BARS);
    if (!ram(tm) || !ram(mm) || !ram(bm) || !ram(root) || !ram(giv) || !ram(barv)) {
        logs("partitura: punteros de la cancion no validos\n"); return track;
    }
    u32 gemP[4], infoP[4], barP[4];
    u32 dv = RD(giv + 4 * diff);
    u32 u = (ram(dv) && ram(RD(dv)) && ram(RD(RD(dv)))) ? RD(RD(RD(dv))) : 0;
    if (!ram(u)) { logs("partitura: tabla gem-info no valida\n"); return track; }
    for (int t = 0; t < 4; t++) {
        u32 tw = RD(root + 0x38 + 4 * t);
        u32 x = ram(tw) ? RD(tw) : 0;
        gemP[t] = ram(x) ? RD(x + 8) : 0;
        infoP[t] = RD(u + 4 * t);
        u32 b1 = RD(barv + 4 * t);
        u32 b2 = ram(b1) ? RD(b1 + 0xc) : 0;
        barP[t] = ram(b2) ? RD(b2 + 0xc) : 0;
        if (!ram(gemP[t]) || !ram(infoP[t]) || !ram(barP[t])) {
            logv("partitura: estructura no valida en pista ", t, 0); return track;
        }
    }

    Chart ch;
    int r = load_chart(c, diff, &ch);
    if (r != 1) { logv("partitura: .rbu no se pudo cargar, codigo ", r, " (se queda la plantilla)"); return track; }

    // commit
    W32(tm + 4, ch.tempo); W32(tm + 8, ch.n_tempo); W32(tm + 0xc, ch.n_tempo);
    W32(mm + 0, ch.meas);  W32(mm + 4, ch.n_meas);  W32(mm + 8, ch.n_meas);
    W32(bm + 0, ch.beat);  W32(bm + 4, ch.n_beat);  W32(bm + 8, ch.n_beat);
    for (int t = 0; t < 4; t++) {
        W32(gemP[t] + 8, ch.gem[t]); W32(gemP[t] + 0xc, ch.n_gem[t]); W32(gemP[t] + 0x10, ch.n_gem[t]);
        W32(infoP[t] + 4, ch.info[t]); W32(infoP[t] + 8, ch.n_gem[t]); W32(infoP[t] + 0xc, ch.n_gem[t]);
        W32(barP[t] + 0xc, ch.bar[t]); W32(barP[t] + 0x10, ch.n_bar[t]); W32(barP[t] + 0x14, ch.n_bar[t]);
        u32 sv = s + S_SOLOS + 0xc * t;
        W32(sv, ch.n_solo[t] ? ch.solo[t] : 0); W32(sv + 4, ch.n_solo[t]); W32(sv + 8, ch.n_solo[t]);
        // bloque de interfaz (song+0x320+0x28*pista), visto en Wake Up Dead con 3 solos de guitarra:
        //   +0x8/+0xC/+0x10 fin de cada solo (ms), +0x18 nº de solos, +0x1C/+0x20/+0x24 inicio (ms). Máximo 3.
        u32 ui = s + S_UIBLK + 0x28 * t;
        int ns = ch.n_solo[t] < 3 ? (int)ch.n_solo[t] : 3;
        W32(ui + 0x18, ns);
        Solo *so = (Solo *)ch.solo[t];
        for (int i = 0; i < 3; i++) {
            float st = i < ns ? so[i].ms : 0.0f, en = i < ns ? so[i].ms + so[i].dur_ms : 0.0f;
            W32(ui + 0x1c + 4 * i, i < ns ? fbits(st) : 0);
            W32(ui + 0x8 + 4 * i, i < ns ? fbits(en) : 0);
        }
    }
    W32(s + S_INITTRACK, c->initial_track);
    W32(s + S_CURTRACK, c->initial_track);

    empty_mask = 0;
    for (int t = 0; t < 4; t++) if (ch.n_gem[t] == 0) empty_mask |= 1 << t;
    if (empty_mask) logv("AVISO: pistas sin gemas (mascara) ", empty_mask, " -> se corrige su fin de pista");
    active_end = c->end_tick;
    active_song = s;
    chart_loads++;
    if (chart_loads <= 30) {
        char b[200]; char *q = sput(b, "partitura: "); q = sput(q, c->folder); q = sput(q, " dif "); q = sdec(q, diff);
        q = sput(q, " gemas "); for (int t = 0; t < 4; t++) { q = sdec(q, ch.n_gem[t]); q = sput(q, t < 3 ? "/" : ""); }
        q = sput(q, " tempo "); q = sdec(q, ch.n_tempo); q = sput(q, " beats "); q = sdec(q, ch.n_beat);
        q = sput(q, " compases "); q = sdec(q, ch.n_meas); q = sput(q, " monton "); q = sdec(q, heap_off); sput(q, " B\n");
        logs(b);
    }
    return c->initial_track;
}

extern void hk_song_init(void);

// ---------------------------------------------------------------------------------------
//  ICONO «C» en la lista de canciones (ver DISEÑO.md, 2026-12-05)
// ---------------------------------------------------------------------------------------
// Los iconos de la interfaz son caracteres de la fuente «IconsSM» (cirílico U+0430..U+044A). La flecha de DLC
// es U+0448 (y U+0449 / U+044A amarilla de «nuevo»). Un guion de la interfaz pone el icono de cada fila con
// FUN_089fd5bc(etiqueta, texto), justo después de poner los títulos con la misma función. La etiqueta del icono
// está 0xD00 bytes detrás de la del título de su fila.
//  1) Fuente: copiamos su bloque de caracteres (cabecera 0x0C + hash u16[64] + dueño + glifos de 16 B) a memoria
//     nuestra con dos glifos más, U+044B («C» blanca) y U+044C («C» amarilla), dibujados en el hueco libre de su
//     textura (CLUT8 «swizzled» 128x128), y repuntamos la fuente a la copia.
//  2) Ganchos en las dos llamadas: con el título apuntamos qué etiquetas son de customs; con el icono, si la
//     fila es de una custom, cambiamos la flecha por la «C».
#include "icono_c.h"
#define CALL_TXT_TITLE 0x089fe7f8u
#define CALL_TXT_ICON  0x089ff464u
#define CALL_TXT_RELOAD 0x089ff470u     // jal FUN_089ef484(etiqueta): vuelve a copiar el texto desde la tabla del idioma
#define FUN_SETTEXT    0x089fd5bcu
#define FUN_RELOAD     0x089ef484u
#define LBL_STRIDX     0x190u           // nº de texto de la tabla del idioma (-1 = texto propio)
#define ICON_TITLE_OFF 0xD00u
#define GLY_N_ORIG     28
#define GLY_HDR        0x90u        // 0x0C cabecera + 64 x u16 hash + u32 dueño
typedef u32 (*settext_t)(u32 label, const char *s, u32 a2, u32 a3);

#define POOL 4                  // cada pantalla puede cargar su propia instancia de la fuente: una copia por instancia
static u8 pool[POOL][GLY_HDR + 32 * 16] __attribute__((aligned(16)));
static int pool_next = 0;
static u32 cur_ref = 0, cur_nb = 0;     // instancia ampliada ahora mismo: puntero del juego y nuestra copia

static int mem_ok(u32 p, u32 n) { return p >= 0x08800000u && p + n <= 0x0C000000u; }
static u16 rd16(u32 a) { return *(volatile u16 *)a; }
static int in_pool(u32 a) { return a >= (u32)pool && a < (u32)pool + sizeof pool; }
static int font_valid(void) { return cur_ref && RD(cur_ref) == cur_nb; }

static u32 tex_off(int x, int y) { return ((y >> 3) * (128 / 16) + (x >> 4)) * 128 + (y & 7) * 16 + (x & 15); }

static void draw_cell(u32 tex, int x0, int y0, const unsigned char *px) {
    for (int j = 0; j < 22; j++)
        for (int i = 1; i < 22; i++)                    // la columna 0 la comparte con el glifo de la izquierda
            *(volatile u8 *)(tex + tex_off(x0 + i, y0 + j)) = px[j * 22 + i];
}

// ¿Es un bloque de glifos de IconsSM vivo y sin ampliar? Devuelve el puntero del juego que lo usa, o 0.
static u32 check_block(u32 g430, u32 *tex_out) {
    u32 gb = g430 - 12 * 16, blk = gb - GLY_HDR;
    if (in_pool(g430) || !mem_ok(blk, GLY_HDR + GLY_N_ORIG * 16)) return 0;
    if (RD(blk + 8) != GLY_N_ORIG || rd16(blk + 0x0C + 2 * 48) != 12 || rd16(gb) != 0x440 ||
        rd16(gb + 8 * 16) != 0x448 || rd16(gb + 10 * 16) != 0x44A || rd16(gb + 11 * 16) != 0x20 ||
        rd16(blk + 0x0C + 2 * 11) != 0 || rd16(blk + 0x0C + 2 * 12) != 0) return 0;
    u32 owner = RD(blk + 0x8C);
    if (!ram(owner) || RD(owner) != 0x00800080u) return 0;
    u32 tex = RD(owner + 0x14), clut = RD(owner + 0x18);
    if (!mem_ok(tex, 0x4000) || clut != tex + 0x4000) return 0;
    u32 ref = 0; int nref = 0;                          // quién usa el bloque: uno solo, poco antes (si no, es basura)
    for (u32 a = blk - 0x400; a < blk; a += 4) if (RD(a) == blk) { ref = a; nref++; }
    if (nref != 1) return 0;
    *tex_out = tex;
    return ref;
}

// Busca la instancia viva de IconsSM y le añade los dos glifos. 1 = hecho, 0 = no está / no cuadra (no se toca nada).
static int font_patch(void) {
    u32 ref = 0, tex = 0, g430 = 0;
    for (u32 a = 0x08800000u; a < 0x0A000000u && !ref; a += 16)
        if (RD(a) == 0x00430430u && RD(a + 4) == 1u && RD(a + 8) == 0x01011616u && RD(a + 12) == 0x00001414u)
            if ((ref = check_block(a, &tex)) != 0) g430 = a;
    if (!ref) return 0;
    u32 gb = g430 - 12 * 16, blk = gb - GLY_HDR;
    u32 h = 0;
    for (int j = 0; j < 22; j++) for (int i = 0; i < 22; i++) h = h * 31 + *(volatile u8 *)(tex + tex_off(1 + i, 87 + j));
    if (h != ICONO_HUELLA_0448) { logx("icono C: la textura no es la esperada, huella ", h); return 0; }
    u8 *cp = pool[pool_next]; pool_next = (pool_next + 1) % POOL;
    mcpy(cp, (void *)blk, GLY_HDR + GLY_N_ORIG * 16);
    u32 nb = (u32)cp, ng = nb + GLY_HDR;
    *(u32 *)(nb + 8) = GLY_N_ORIG + 2;
    *(u16 *)(nb + 0x0C + 2 * 11) = GLY_N_ORIG;          // U+044B & 63 = 11
    *(u16 *)(nb + 0x0C + 2 * 12) = GLY_N_ORIG + 1;      // U+044C & 63 = 12
    mcpy((void *)(ng + GLY_N_ORIG * 16), (void *)(gb + 8 * 16), 16);         // métricas de la flecha blanca
    *(u16 *)(ng + GLY_N_ORIG * 16) = 0x44B; *(u16 *)(ng + GLY_N_ORIG * 16 + 2) = 43; *(u16 *)(ng + GLY_N_ORIG * 16 + 4) = 87;
    mcpy((void *)(ng + (GLY_N_ORIG + 1) * 16), (void *)(gb + 10 * 16), 16);  // métricas de la amarilla
    *(u16 *)(ng + (GLY_N_ORIG + 1) * 16) = 0x44C; *(u16 *)(ng + (GLY_N_ORIG + 1) * 16 + 2) = 64; *(u16 *)(ng + (GLY_N_ORIG + 1) * 16 + 4) = 87;
    draw_cell(tex, 43, 87, ICONO_C_BLANCO);
    draw_cell(tex, 64, 87, ICONO_C_AMARILLO);
    sceKernelDcacheWritebackRange((void *)tex, 0x4000);
    sceKernelDcacheWritebackRange(cp, sizeof pool[0]);
    W32(ref, nb);
    sceKernelDcacheWritebackRange((void *)ref, 4);
    cur_ref = ref; cur_nb = nb;
    static int nlog = 0;
    if (nlog++ < 20) logx("icono C: fuente IconsSM ampliada; bloque ", blk);
    return 1;
}

// Antes de rellenar la lista: si la fuente de ahora no está ampliada, se amplía (como mucho un intento cada 0,5 s).
static int ensure_font(void) {
    if (font_valid()) return 1;
    static u32 last = 0; static int tried = 0;
    u32 now = sceKernelGetSystemTimeLow();
    if (tried && now - last < 500000u) return 0;
    tried = 1; last = now;
    return font_patch();
}

#define ROWS 256
static struct { u32 label; u8 custom; } rows[ROWS];
static int rows_next = 0;

static int is_custom_title(const char *s) {
    if (!mem_ok((u32)s, 64) || !s[0]) return 0;
    for (int i = 0; i < n_customs; i++) {
        if (customs[i].dead) continue;
        const char *t = customs[i].title; int k = 0;
        while (t[k] && t[k] == s[k]) k++;
        if (!t[k] && !s[k]) return 1;
    }
    return 0;
}

u32 hk_txt_title(u32 label, const char *s, u32 a2, u32 a3) {
    int c = is_custom_title(s), k;
    if (c) ensure_font();
    for (k = 0; k < ROWS && rows[k].label != label; k++) ;
    if (k == ROWS) { k = rows_next; rows_next = (rows_next + 1) % ROWS; rows[k].label = label; }
    rows[k].custom = (u8)c;
    return ((settext_t)FUN_SETTEXT)(label, s, a2, a3);
}

static const char STR_C[] = "\xD1\x8B", STR_C_NEW[] = "\xD1\x8C";
static u32 c_label = 0;          // etiqueta a la que acabamos de poner la «C» (la recarga desde la tabla se salta)
u32 hk_txt_icon(u32 label, const char *s, u32 a2, u32 a3) {
    c_label = 0;
    if (font_valid() && mem_ok((u32)s, 4) && (u8)s[0] == 0xD1 && (u8)s[1] >= 0x88 && (u8)s[1] <= 0x8A && !s[2]) {
        u32 t = label - ICON_TITLE_OFF;
        for (int k = 0; k < ROWS; k++)
            if (rows[k].label == t) { if (rows[k].custom) { s = ((u8)s[1] == 0x8A) ? STR_C_NEW : STR_C; c_label = label; } break; }
    }
    return ((settext_t)FUN_SETTEXT)(label, s, a2, a3);
}

// Tras poner el texto, el juego guarda en la etiqueta el nº de texto (etiqueta+0x190) y llama a FUN_089ef484, que lo
// vuelve a copiar desde la tabla del idioma (y pisaría la «C»). Con -1 la etiqueta lleva texto propio y no se recarga.
typedef int (*reload_t)(u32 label);
int hk_txt_reload(u32 label) {
    if (label && label == c_label) {
        c_label = 0;
        *(volatile u32 *)(label + LBL_STRIDX) = 0xFFFFFFFFu;
        return 0;
    }
    return ((reload_t)FUN_RELOAD)(label);
}

static void patch(u32 addr, u32 ins) {
    *(volatile u32 *)addr = ins;
    sceKernelDcacheWritebackRange((void *)addr, 4);
    sceKernelIcacheInvalidateRange((void *)addr, 4);
}

#define JMP(a) (0x08000000u | (((u32)(a) & 0x0FFFFFFFu) >> 2))
static int hooked_list = 0, hooked_boot = 0, hooked_song = 0, hooked_txt = 0;
static int install_hooks(void) {
    int n = 0;
    if (RD(CALL_TXT_TITLE) == JAL(FUN_SETTEXT) && RD(CALL_TXT_ICON) == JAL(FUN_SETTEXT) && RD(CALL_TXT_RELOAD) == JAL(FUN_RELOAD)) {
        patch(CALL_TXT_TITLE, JAL(hk_txt_title)); patch(CALL_TXT_ICON, JAL(hk_txt_icon));
        patch(CALL_TXT_RELOAD, JAL(hk_txt_reload)); hooked_txt = 1;
    } else logs("AVISO: sin gancho del icono C (instrucciones inesperadas)\n");
    if (heap && RD(CALL_SONG_INIT) == INS_JR_T9) { patch(CALL_SONG_INIT, JMP(hk_song_init)); hooked_song = 1; n++; }
    else logx("AVISO: sin gancho de partitura (instruccion o monton): ", RD(CALL_SONG_INIT));
    if (RD(CALL_VERIFY_LIST) == JAL(FUN_VERIFY)) { patch(CALL_VERIFY_LIST, JAL(hk_verify_entry)); hooked_list = 1; n++; }
    else logx("AVISO: instruccion inesperada en CALL_VERIFY_LIST: ", RD(CALL_VERIFY_LIST));
    if (RD(CALL_VERIFY_BOOT) == JAL(FUN_VERIFY)) { patch(CALL_VERIFY_BOOT, JAL(hk_verify_entry)); hooked_boot = 1; n++; }
    else logx("AVISO: instruccion inesperada en CALL_VERIFY_BOOT: ", RD(CALL_VERIFY_BOOT));
    return n;
}
static void remove_hooks(void) {
    if (hooked_txt) {
        patch(CALL_TXT_TITLE, JAL(FUN_SETTEXT)); patch(CALL_TXT_ICON, JAL(FUN_SETTEXT));
        patch(CALL_TXT_RELOAD, JAL(FUN_RELOAD)); hooked_txt = 0;
    }
    if (hooked_song) { patch(CALL_SONG_INIT, INS_JR_T9); hooked_song = 0; }
    if (hooked_list) { patch(CALL_VERIFY_LIST, JAL(FUN_VERIFY)); hooked_list = 0; }
    if (hooked_boot) { patch(CALL_VERIFY_BOOT, JAL(FUN_VERIFY)); hooked_boot = 0; }
}

// ---------------------------------------------------------------------------------------
//  Red de seguridad: fin de pista de las pistas vacías
// ---------------------------------------------------------------------------------------
// FUN_08a878f0 (inicio/reinicio de canción) calcula para cada instrumento
//   game + 0x40 + i*0x130 + 0x124  (= game + 0x164 + i*0x130) = tick de la última gema + gema.campo0C
// y la canción solo termina cuando el reloj (game+0x658, en ticks) supera TODOS + 0x780.
// Con una pista vacía lee la "gema -1" (basura) y la canción no termina nunca. Les ponemos el
// fin de la pista que acaba más tarde. (Nuestro conversor no generará pistas vacías.)
#define PTR_GAME      0x08b7d828u
#define G_INST_END    0x164
#define G_INST_STRIDE 0x130
static volatile int quit = 0;
#define FORCE_END     0x08b7d80cu   // !=0 -> el bucle de partida da la canción por terminada (camino de fin)
#define G_CLOCK       0x658         // float, ticks
static float u_to_f(u32 u) { union { float f; u32 u; } x; x.u = u; return x.f; }
static int watch_thread(SceSize a, void *p) {
    float last_clock = -1; int still = 0; int forced = 0; u32 forced_song = 0;
    while (!quit) {
        sceKernelDelayThread(25000);
        u32 s = RD(PTR_SONG), g = RD(PTR_GAME);
        if (!active_song || s != active_song || !ram(g)) { still = 0; last_clock = -1; continue; }
        // 1) pistas vacías: su fin = el de la pista más tardía
        int m = empty_mask, best = 0;
        for (int t = 0; t < 4; t++)
            if (!(m & (1 << t))) { int e = (int)RD(g + G_INST_END + t * G_INST_STRIDE); if (e > best && e < 0x10000000) best = e; }
        if (m && best > 0)
            for (int t = 0; t < 4; t++)
                if ((m & (1 << t)) && (int)RD(g + G_INST_END + t * G_INST_STRIDE) != best)
                    W32(g + G_INST_END + t * G_INST_STRIDE, best);
        // 2) fin de canción: el aviso de "audio terminado" del decodificador no llega con nuestras customs (pendiente
        //    de RE); si el reloj ya pasó el final de TODAS las pistas (+0x780, como el propio juego) y el audio lleva
        //    0,5 s parado, forzamos el fin por la misma vía que el juego (0x08b7d80c).
        float clk = u_to_f(RD(g + G_CLOCK));
        int all_done = best > 0;
        for (int t = 0; t < 4 && all_done; t++)
            if (clk < (float)((int)RD(g + G_INST_END + t * G_INST_STRIDE) + 0x780)) all_done = 0;
        if (clk == last_clock) still++; else still = 0;
        last_clock = clk;
        if (forced && forced_song != s) forced = 0;
        // 0.7: si el .rbu trae el tick de fin del audio, se termina AL LLEGAR ahí (sin esperar a ver el reloj parado:
        // eso eran ~0,5 s de banda congelada). Si no lo trae, como antes: reloj parado 0,5 s (20 vueltas de 25 ms).
        int por_fin = active_end > 0 && clk >= (float)active_end;
        if (all_done && (por_fin || still >= 20) && !forced && RD(FORCE_END) == 0) {
            W32(FORCE_END, 1);
            forced = 1; forced_song = s;
            logv(por_fin ? "fin de cancion (fin del audio), reloj=" : "fin de cancion forzado (reloj parado tras el final), reloj=",
                 (int)clk, 0);
        }
        if (clk < 1000) forced = 0;     // reinicio de la canción
    }
    return 0;
}

// ---------------------------------------------------------------------------------------
int module_start(SceSize args, void *argp) {
    sceIoMkdir(DIR, 0777);
    logs("==== rbcustoms " VERSION " ====\n");
    crc_init();
    discover_customs();
    {   // también sin customs: pueden llegar por el multijugador
        SceUID b = sceKernelAllocPartitionMemory(2, "rbcustoms", PSP_SMEM_High, HEAP_SIZE, NULL);
        if (b >= 0) heap = (u8 *)sceKernelGetBlockHeadAddr(b);
        logx("monton de partituras: ", (u32)heap);
        logv("ganchos instalados: ", install_hooks(), " de 3");
        SceUID th = sceKernelCreateThread("rbcustoms_watch", watch_thread, 0x30, 0x1000, 0, NULL);
        if (th >= 0) sceKernelStartThread(th, 0, NULL);
    }
    return 0;
}

int module_stop(SceSize args, void *argp) {
    quit = 1;
    remove_hooks();
    return 0;
}
