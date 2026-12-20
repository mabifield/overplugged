f = r'E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\plugin\src\custom.c'
t = open(f, encoding='utf-8', newline='').read()
a = '    for (int i = g_recv_n - 1; i >= 0; i--) {\n        Recv *r = &g_recv[i];\n        r->folder[FP_NAME - 1]'
assert t.count(a) == 1
t = t.replace(a, '''    crc_add(0, buf, 0);                               // la tabla, antes de que la usen dos hilos
    for (int pass = 0; pass < 8; pass++) {            // restos de una descarga cortada (TMP_*)
        static SceIoDirent de; char x[FP_NAME]; int found = 0;
        int d = sceIoDopen(MUSIC);
        if (d < 0) break;
        memset(&de, 0, sizeof(de));
        while (!found && sceIoDread(d, &de) > 0) {
            if (!memcmp(de.d_name, "TMP_", 4) && strlen(de.d_name) < FP_NAME) { strncpy(x, de.d_name + 4, FP_NAME); found = 1; }
            memset(&de, 0, sizeof(de));
        }
        sceIoDclose(d);
        if (!found) break;
        rm_dir("TMP_", x);
    }
''' + a)
open(f, 'w', encoding='utf-8', newline='').write(t)
