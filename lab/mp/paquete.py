import zipfile
M = "E:/Claude Code/SteamDeck-RockBandMP/rbu-multiplayer-unstable/"
C = "E:/Claude Code/RockBandModded/CUSTOMS/"
o = C + "PARA LA DECK/MULTIJUGADOR + CUSTOMS (v11, las dos Deck).zip"
L = """MULTIJUGADOR v11 + CUSTOMS 0.5 (prueba)

Las DOS Deck necesitan estos dos plugins. El multijugador 11 no se conecta con el 10.

1. Cierra PPSSPP.
2. Haz una copia de tu partida (PSP/SAVEDATA) y de las carpetas PSP/PLUGINS/rbmulti y PSP/PLUGINS/rbcustoms.
3. Copia la carpeta PSP de este zip sobre la carpeta PSP que usa PPSSPP.
4. Abre el juego en las dos.

Para volver atrás: en las dos, pon otra vez tus carpetas antiguas de PLUGINS.
"""
with zipfile.ZipFile(o, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in ('rbmulti.prx', 'plugin.ini'):
        z.write(M + 'dist/rbmulti/' + f, 'PSP/PLUGINS/rbmulti/' + f)
    for f in ('rbcustoms.prx', 'plugin.ini'):
        z.write(C + 'plugin/' + f, 'PSP/PLUGINS/rbcustoms/' + f)
    z.writestr('LEEME.txt', L)
print(zipfile.ZipFile(o).testzip(), zipfile.ZipFile(o).namelist())
open(M + "MODLOG.md", 'a', encoding='utf-8').write("""
### 2026-12-02 — descarga de customs (v11 + rbcustoms 0.5)
- custom.c: envío por PDP 0x0D16 (ventana 64, acuse con mapa de bits, CRC por trozo, huella final), TMP_X -> X, la del jugador en COPIA_X,
  lista en recibidas.bin (RECV_MAX 32). Solo se borra si la huella sigue siendo la recibida. recv_boot deshace cortes.
- mp.c: x_tick/draw_xbar/draw_xask (reparto), PH_KEEP (keep_tick) en el menú principal. mpdbg 30 N = perder 1 de N; 31 = cortar.
- rbcustoms 0.5: api_refresh(carpeta) en caliente; rbmulti la encuentra siguiendo el jal de 0x08a2e7c4 (marca RBCA delante).
- Prueba: CUSTOMS/lab/mp/desctest.py (cancelar, 10 % pérdidas, falta, distinta, apagón, borrar, quedarse, sustituir): todo BIEN en local.
- Sin probar: las Deck, setlist por turnos, memoria llena.
""")
open("C:/Users/usuario/.claude/projects/E--Claude-Code/memory/rbu-multi-customs.md", 'a', encoding='utf-8').write("""
**2026-12-02 (3.ª parte): DESCARGA HECHA** y probada en local (desctest.py, todo bien). Diseño elegido por el usuario: barra abajo + lista única.
Paquete: `CUSTOMS/PARA LA DECK/MULTIJUGADOR + CUSTOMS (v11, las dos Deck).zip` (paquete.py). SIGUIENTE: que lo prueben en las dos Deck.
Copias: SteamDeck-RockBandMP/backups, CUSTOMS/backups/plugin-0.4-20261202.
""")
