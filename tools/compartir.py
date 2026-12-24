"""PREPARAR PARA COMPARTIR: hace un .zip limpio de la carpeta portátil para pasárselo a otra persona.

Va solo el programa (lista blanca). NO van:
  - nada del juego: tools\\plantilla (la partitura del DLC Constant Motion de quien la usa), ni audio, ni partituras;
  - las canciones y el trabajo de quien la usa: RELEASES, Canciones, tools\\proyectos;
  - lo que es de cada PC: tools\\gpu (paquete de su tarjeta, varios GB), gpu_comprobada.json, tools\\gpu-libs;
  - los pesos de RoFormer (tools\\modelos_sep): su licencia no está clara; se descargan solos la primera vez.
Antes de cerrar el zip repasa la lista: si encuentra algo que no debe ir (p. ej. un BEATMATCH.STR.EDAT), NO lo crea.

Uso (desde la carpeta portátil): «Preparar para compartir.bat», o  tools\\python\\python.exe tools\\compartir.py [destino.zip]
"""
import os, sys, re, shutil, zipfile, time

HERE = os.path.dirname(os.path.abspath(__file__))          # tools
RAIZ = os.path.dirname(HERE)                                 # carpeta portátil
NOMBRE = os.path.basename(RAIZ)
# nombre corto para el zip y su carpeta: al «Extraer todo» del Explorador queda Descargas\<zip>\<carpeta>\… y cada letra cuenta
CORTO = re.sub(r"\s*portable\s*", " ", NOMBRE, flags=re.I).strip() or NOMBRE

# lo que va (lista blanca), relativo a la carpeta portátil
CARPETAS_VACIAS = ["RELEASES", "Canciones", os.path.join("tools", "plantilla"), os.path.join("tools", "proyectos")]
CARPETAS = ["MAIN PLUGIN", os.path.join("tools", "python"), os.path.join("tools", "atracdenc"),
            os.path.join("tools", "modelos"), os.path.join("tools", "hf")]
TOOLS_FICHEROS = re.compile(r".*\.py$|^editor\.html$|^ref_header\.at3$|^ref_preview_header\.at3$|^VERSION\.txt$", re.I)
RAIZ_FICHEROS = re.compile(r".*\.bat$|^LÉEME\.txt$|^LICENSE(\.txt)?$|^THIRD_PARTY\.md$", re.I)
SALTAR = re.compile(r"(^|[\\/])(__pycache__)([\\/]|$)|\.pyc$|[\\/]direct_url\.json$", re.I)   # direct_url.json: rutas de ESTE PC
# dentro de tools\python sobran las cabeceras de C++ de torch (solo sirven para compilar): ~rutas largas y MB
SALTAR_PY = [os.path.join("tools", "python", "Lib", "site-packages", "torch", "include")]

# lo que NUNCA debe ir: si aparece, no se crea el zip
PROHIBIDO = [
    (re.compile(r"\.(edat|str|atm|rbu|mogg|ckpt)$", re.I), "fichero del juego, partitura o pesos de RoFormer"),
    (re.compile(r"beatmatch", re.I), "partitura del juego"),
    (re.compile(r"gpu_comprobada\.json$", re.I), "comprobación de la tarjeta de ESTE PC"),
]
AUDIO = re.compile(r"\.(mp3|ogg|opus|flac|wav|m4a|at3|oma)$", re.I)         # audio fuera de tools\python: no va
AT3_PERMITIDOS = {"ref_header.at3": 400, "ref_preview_header.at3": 400}       # solo cabeceras (sin audio), en bytes


def lista():
    """-> [(ruta absoluta, ruta dentro del zip)], [carpetas vacías dentro del zip]"""
    out = []
    for f in sorted(os.listdir(RAIZ)):
        if os.path.isfile(os.path.join(RAIZ, f)) and RAIZ_FICHEROS.match(f):
            out.append(f)
    for f in sorted(os.listdir(HERE)):
        if os.path.isfile(os.path.join(HERE, f)) and TOOLS_FICHEROS.match(f):
            out.append(os.path.join("tools", f))
    for c in CARPETAS:
        base = os.path.join(RAIZ, c)
        if not os.path.isdir(base):
            continue
        for r, ds, fs in os.walk(base):
            rel_r = os.path.relpath(r, RAIZ)
            if any(rel_r == s or rel_r.startswith(s + os.sep) for s in SALTAR_PY):
                ds[:] = []; continue
            ds[:] = [d for d in ds if d != "__pycache__"]
            for f in fs:
                rel = os.path.join(rel_r, f)
                if not SALTAR.search(rel):
                    out.append(rel)
    if os.path.join("tools", "hf") in CARPETAS:      # en tools\hf solo los pesos de Demucs
        out = [r for r in out if not r.startswith(os.path.join("tools", "hf") + os.sep)
               or os.sep + "models--adefossez--HTDemucs-6s" + os.sep in r]
    return out


INSTALADORES = ("Instalar en Windows.bat", "Instalar en Steam Deck o Linux.sh")   # tools/instaladores (crear_portatil)


def revisar(rels):
    """-> lista de problemas (vacía = todo bien)."""
    mal = []
    for rel in rels:
        nombre = os.path.basename(rel)
        en_python = rel.startswith(os.path.join("tools", "python") + os.sep)
        for rx, por in PROHIBIDO:
            if rx.search(nombre) and not en_python:
                mal.append(f"{rel}  ({por})")
        if AUDIO.search(nombre) and not en_python:
            lim = AT3_PERMITIDOS.get(nombre.lower())
            if lim is None or os.path.dirname(rel) != "tools" or os.path.getsize(os.path.join(RAIZ, rel)) > lim:
                mal.append(f"{rel}  (audio: no se reparte)")
        if rel.startswith("MAIN PLUGIN" + os.sep) and not re.search(r"\.(zip|txt)$", nombre, re.I) \
                and nombre not in INSTALADORES:
            mal.append(f"{rel}  (en MAIN PLUGIN solo van el zip del plugin, su LÉEME y los dos instaladores)")
    # el zip del plugin: que no lleve canciones dentro
    for rel in rels:
        if rel.startswith("MAIN PLUGIN" + os.sep) and rel.lower().endswith(".zip"):
            try:
                for n in zipfile.ZipFile(os.path.join(RAIZ, rel)).namelist():
                    if "/MUSIC/" in n.upper().replace("\\", "/") or re.search(r"\.(edat|atm|rbu|at3)$", n, re.I):
                        mal.append(f"{rel} -> {n}  (el plugin no debe llevar canciones ni ficheros del juego)")
            except zipfile.BadZipFile:
                mal.append(f"{rel}  (zip roto)")
    return mal


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # el zip lleva la versión completa (tools\VERSION.txt): «RBU Custom Songs v0.7.1.zip»; la carpeta de dentro, CORTO
    try: ver = open(os.path.join(HERE, "VERSION.txt"), encoding="utf-8").read().strip()
    except OSError: ver = ""
    nombre_zip = (re.sub(r"\s*v[\d.]+\s*$", "", CORTO) + " v" + ver) if ver else CORTO
    destino = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(RAIZ), nombre_zip + ".zip")
    destino = os.path.abspath(destino)
    if os.path.normcase(destino).startswith(os.path.normcase(RAIZ) + os.sep):
        print("ERROR: el zip no puede ir dentro de la propia carpeta portátil."); return 1
    print(f"Preparando una copia limpia de «{NOMBRE}» para compartir…\n", flush=True)
    rels = lista()
    falta = [c for c in (os.path.join("tools", "python", "python.exe"), os.path.join("tools", "importar.py"),
                         os.path.join("tools", "editor.py"), os.path.join("tools", "editor.html")) if c not in rels]
    if falta:
        print("ERROR: a esta carpeta le falta parte del programa: " + ", ".join(falta)); return 1
    mal = revisar(rels)
    if mal:
        print("NO SE HA CREADO EL ZIP: hay cosas que no se pueden compartir:\n  " + "\n  ".join(mal[:30]))
        if len(mal) > 30: print(f"  … y {len(mal) - 30} más")
        return 1
    total = sum(os.path.getsize(os.path.join(RAIZ, r)) for r in rels)
    libre = shutil.disk_usage(os.path.dirname(destino)).free
    if libre < total * 0.8 + 200e6:
        print(f"ERROR: no hay sitio en el disco para el zip (hacen falta ~{total * 0.6 / 1e9:.1f} GB, "
              f"quedan {libre / 1e9:.1f} GB)."); return 1
    print(f"{len(rels)} ficheros ({total / 1e9:.2f} GB sin comprimir). Comprimiendo, tarda unos minutos…", flush=True)
    tmp = destino + ".parcial"
    t0, hecho, ultimo = time.time(), 0, 0
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
            for c in CARPETAS_VACIAS:
                z.writestr(zipfile.ZipInfo(CORTO + "/" + c.replace(os.sep, "/") + "/"), b"")
            for rel in rels:
                z.write(os.path.join(RAIZ, rel), CORTO + "/" + rel.replace(os.sep, "/"))
                hecho += os.path.getsize(os.path.join(RAIZ, rel))
                pc = int(100 * hecho / max(total, 1))
                if pc >= ultimo + 10:
                    ultimo = pc - pc % 10; print(f"  {ultimo} %", flush=True)
        os.replace(tmp, destino)
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise
    print(f"\nLISTO ({time.time() - t0:.0f} s): {destino}  ({os.path.getsize(destino) / 1e6:.0f} MB)")
    print("Va sin tus canciones, sin la plantilla del DLC y sin lo de tu tarjeta gráfica: quien lo reciba lo descomprime\n"
          "en una carpeta corta (C:\\RBU o la raíz del USB) y sigue el LÉEME.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
