import os
os.chdir(r'E:\Claude Code\RockBandModded\CUSTOMS\plugin')
t = open('main.c', encoding='utf-8', newline='').read()
crlf = '\r\n' in t
t = t.replace('\r\n', '\n')


def s(a, b):
    global t
    assert t.count(a) == 1, (a, t.count(a))
    t = t.replace(a, b)


s('#define VERSION "0.4 (fase 2: fin de cancion)"', '#define VERSION "0.5 (canciones en caliente)"')
s('    int  tdiff[5];             // bat', '    int  dead;                 // se ha borrado de la memory stick\n    int  tdiff[5];             // bat')

a = t.index('static void discover_customs(void) {')
b = t.index('// ----', a)
t = t[:a] + r'''// Lee una carpeta en *c. 1 = bien; 0 = no es una custom utilizable.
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

''' + t[b:]

a = t.index('static void inject(u32 jb) {')
b = t.index('// ----', a)
t = t[:a] + r'''static void fill_entry(u32 e, Custom *c) {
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

''' + t[b:]

s('// ---------------------------------------------------------------------------------------\n//  FASE 2: partitura propia al arrancar', r'''// ---------------------------------------------------------------------------------------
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
//  FASE 2: partitura propia al arrancar''')
s('static int hk_verify(u32 *entry14, u32 *out) {', 'int hk_verify(u32 *entry14, u32 *out) {')
assert t.count('JAL(hk_verify)') == 2
t = t.replace('JAL(hk_verify)', 'JAL(hk_verify_entry)')
s('    if (n_customs > 0) {\n        SceUID b', '    {   // también sin customs: pueden llegar por el multijugador\n        SceUID b')
open('main.c', 'w', encoding='utf-8', newline='').write(t.replace('\n', '\r\n') if crlf else t)
h = open('hook.S', encoding='utf-8', newline='').read()
h += '''
# Entrada del gancho de validación. Los dos datos de delante son la puerta para rbmulti: sigue el `jal` que
# ponemos en 0x08a2e7c4 hasta aquí, comprueba la marca "RBCA" y llama a api_refresh(carpeta).
	.align 3
	.word 0x41434252
	.word api_refresh
	.global hk_verify_entry
hk_verify_entry:
	j     hk_verify
	nop
'''
open('hook.S', 'w', encoding='utf-8', newline='').write(h)
print('ok')
