#!/bin/bash
# Instala los plugins de Rock Band Unplugged (canciones custom + multijugador) en PPSSPP de Linux / Steam Deck.
# Copia «Plugins (instalar una vez).zip» (de esta misma carpeta) en la memstick de PPSSPP y activa en PPSSPP
# «Plugins» y la red (la usa el multijugador). Solo hace falta una vez, y otra cuando haya una versión nueva.
# Uso: bash "Instalar en Steam Deck o Linux.sh"  [carpeta de la memstick, si PPSSPP la tiene en otro sitio]
DIR="$(cd "$(dirname "$0")" && pwd)"
ZIP="$DIR/Plugins (instalar una vez).zip"
fin() { echo; echo "$1"; echo; read -r -p "Pulsa Intro para cerrar." _ || true; exit "${2:-0}"; }
[ -f "$ZIP" ] || fin "No encuentro «Plugins (instalar una vez).zip» al lado de este archivo." 1
MS="$1"
if [ -z "$MS" ]; then
  for c in "$HOME/.var/app/org.ppsspp.PPSSPP/config/ppsspp" "$HOME/.config/ppsspp"; do
    [ -d "$c/PSP" ] && { MS="$c"; break; }
  done
fi
[ -n "$MS" ] && [ -d "$MS/PSP" ] || fin "No encuentro la memstick de PPSSPP. Abre PPSSPP una vez, o pásala como argumento:
  bash \"$0\" /ruta/a/la/memstick   (la carpeta que tiene dentro PSP)" 1
if pgrep -i "^ppsspp" >/dev/null 2>&1; then fin "Cierra PPSSPP antes (al cerrarse reescribe sus ajustes y se perdería el cambio)." 1; fi
python3 - "$ZIP" "$MS" <<'EOF' || fin "No se ha podido descomprimir el zip." 1
import sys, zipfile, os
z = zipfile.ZipFile(sys.argv[1]); ms = sys.argv[2]
for n in z.namelist():
    if not n.startswith("PSP/") or ".." in n: continue          # solo lo de PSP/
    d = os.path.join(ms, *n.split("/"))
    if n.endswith("/"): os.makedirs(d, exist_ok=True); continue
    os.makedirs(os.path.dirname(d), exist_ok=True)
    with z.open(n) as s, open(d, "wb") as o: o.write(s.read())
    print("  copiado", n)
EOF
INI="$MS/PSP/SYSTEM/ppsspp.ini"
if [ -f "$INI" ]; then
  [ -f "$INI.antes-de-rbu" ] || cp "$INI" "$INI.antes-de-rbu"
  sed -i 's/^LoadPlugins = .*/LoadPlugins = True/; s/^EnableWlan = .*/EnableWlan = True/' "$INI"
  grep -E "^(LoadPlugins|EnableWlan) = " "$INI" | sed 's/^/  /'
  grep -q "^LoadPlugins = True" "$INI" || fin "Plugins copiados, pero no veo el ajuste de plugins: en PPSSPP activa Ajustes > Sistema > Plugins (y Ajustes > Redes > WLAN)."
  fin "Listo. Plugins y red activados. Abre el juego (desde el menú, no desde un estado guardado)."
else
  fin "Plugins copiados. No he encontrado los ajustes de PPSSPP: en PPSSPP activa Ajustes > Sistema > Plugins y Ajustes > Redes > WLAN."
fi
