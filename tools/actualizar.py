"""ACTUALIZAR la carpeta portátil SIN PERDER LO TUYO («Actualizar.bat», usuario 2026-11-30).

Actualiza SIEMPRE la carpeta donde está «Actualizar.bat». Se arrastra encima el paquete nuevo:
  * el .zip que te han pasado («Overplugged v1.1.1.zip»), o
  * la carpeta nueva ya descomprimida.
Quien tenga una versión antigua (p. ej. la «v1.0», que no traía este .bat) copia «Actualizar.bat» dentro de su carpeta
y arrastra encima el paquete nuevo: el .bat saca este programa del paquete (así se usa siempre el más reciente).

Qué hace: comprueba (programa cerrado, paquete nuestro, que no sea más antiguo), dice qué va a cambiar y pregunta,
guarda copia de lo que sustituye (tools\\_respaldo), copia SOLO el programa (lista cerrada, la misma idea que
compartir.py) y comprueba que arranca; si no, lo deja como estaba.
NUNCA toca: Canciones, RELEASES, tools\\proyectos, tools\\plantilla, tools\\modelos_sep, tools\\gpu, tools\\ffmpeg,
tools\\ajustes.json, tools\\gpu_comprobada.json.

Python en uso: los ficheros de tools\\python no se pueden cambiar mientras este mismo Python está abierto -> se dejan
en tools\\_pendiente\\python y el .bat los pone con robocopy al terminar (código de salida 3) y llama a --comprobar.
El propio «Actualizar.bat» también se deja en _pendiente: cmd lee el .bat mientras lo ejecuta y no se puede pisar.

Uso (lo hace el .bat):  python -I actualizar.py --carpeta <carpeta portátil> [--comprobar] [<zip o carpeta nueva>]
Sin consola (pruebas): RBU_RESPUESTA=S responde a las preguntas.
"""
import os, sys, re, zlib, time, shutil, zipfile, subprocess, argparse

# ------------------------------------------------------------------------------------------ qué es «programa»
CARPETAS_PROGRAMA = ["MAIN PLUGIN", "tools/python", "tools/atracdenc", "tools/modelos", "tools/hf"]
TOOLS_FICHEROS = re.compile(r".*\.py$|^editor\.html$|^ref_header\.at3$|^ref_preview_header\.at3$|^VERSION\.txt$", re.I)
RAIZ_FICHEROS = re.compile(r".*\.bat$|^LÉEME\.txt$|^LICENSE(\.txt)?$|^THIRD_PARTY\.md$", re.I)
SALTAR = re.compile(r"(^|/)__pycache__(/|$)|\.pyc$", re.I)
HF_DEMUCS = "/models--adefossez--HTDemucs-6s/"
# lo tuyo: jamás se escribe ni se borra aquí
NUNCA = ["Canciones", "RELEASES", "tools/proyectos", "tools/plantilla", "tools/modelos_sep", "tools/gpu",
         "tools/ffmpeg", "tools/ajustes.json", "tools/gpu_comprobada.json", "tools/_respaldo", "tools/_pendiente"]
CARPETAS_VACIAS = ["Canciones", "RELEASES", "tools/proyectos", "tools/plantilla"]
BATS_VIEJOS = ["Abrir Rock Band Customs.bat", "Editar canciones.bat",           # nombres de versiones anteriores (también ficheros que ya no van)
               "MAIN PLUGIN/rbcustoms plugin (instalar una vez).zip", "MAIN PLUGIN/Multijugador (las dos Deck).zip"]
ESTE_BAT = "Actualizar.bat"


def es_programa(rel):
    rel = rel.replace("\\", "/").strip("/")
    if not rel or SALTAR.search(rel): return False
    if any(rel == n or rel.startswith(n + "/") for n in NUNCA): return False
    if "/" not in rel: return bool(RAIZ_FICHEROS.match(rel))
    if rel.startswith("tools/") and rel.count("/") == 1: return bool(TOOLS_FICHEROS.match(rel[6:]))
    if rel.startswith("tools/hf/") and HF_DEMUCS not in "/" + rel + "/": return False
    return any(rel.startswith(c + "/") for c in CARPETAS_PROGRAMA)


def version_de(txt):
    """'0.7.1' -> (0, 7, 1); None si no hay."""
    if not txt: return None
    n = re.findall(r"\d+", txt.strip().splitlines()[0])
    return tuple(int(x) for x in n) if n else None


def vtxt(v): return ".".join(map(str, v)) if v else "antigua (sin número)"


def crc_fichero(p):
    c = 0
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b: return c & 0xFFFFFFFF
            c = zlib.crc32(b, c)


# ------------------------------------------------------------------------------------------ el paquete nuevo
class Paquete:
    """Zip o carpeta con el programa nuevo -> self.ficheros {rel: (tamaño, crc o None)}, self.version."""
    def __init__(self, ruta):
        self.ruta = ruta
        self.zip = None
        if os.path.isfile(ruta):
            if not zipfile.is_zipfile(ruta): raise ValueError("eso no es un .zip")
            self.zip = zipfile.ZipFile(ruta)
            nombres = [i for i in self.zip.infolist() if not i.is_dir()]
            raices = {i.filename.split("/")[0] for i in nombres}
            # el zip de compartir.py lleva una carpeta arriba; se admite también sin ella
            self.pre = (raices.pop() + "/") if len(raices) == 1 and all("/" in i.filename for i in nombres) else ""
            self.info = {i.filename[len(self.pre):]: i for i in nombres}
            self.ficheros = {r: (i.file_size, i.CRC) for r, i in self.info.items() if es_programa(r)}
            v = self.info.get("tools/VERSION.txt")
            self.version = version_de(self.zip.read(v).decode("utf-8", "replace")) if v else None
        elif os.path.isdir(ruta):
            self.ficheros = {}
            for r, ds, fs in os.walk(ruta):
                rr = os.path.relpath(r, ruta).replace("\\", "/")
                rr = "" if rr == "." else rr + "/"
                ds[:] = [d for d in ds if not any((rr + d) == n for n in NUNCA) and d != "__pycache__"]
                for f in fs:
                    if es_programa(rr + f):
                        self.ficheros[rr + f] = (os.path.getsize(os.path.join(r, f)), None)
            vp = os.path.join(ruta, "tools", "VERSION.txt")
            self.version = version_de(open(vp, encoding="utf-8").read()) if os.path.exists(vp) else None
        else:
            raise ValueError("no encuentro eso")
        if not all(k in self.ficheros for k in ("tools/importar.py", "tools/editor.py")):
            raise ValueError("no es un paquete de Overplugged (le falta el programa)")

    def crc(self, rel):
        t, c = self.ficheros[rel]
        return c if c is not None else crc_fichero(os.path.join(self.ruta, rel))

    def copiar_a(self, rel, destino):
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        tmp = destino + ".nuevo"
        if self.zip:
            with self.zip.open(self.info[rel]) as a, open(tmp, "wb") as b: shutil.copyfileobj(a, b, 1 << 20)
        else:
            shutil.copyfile(os.path.join(self.ruta, rel), tmp)
        os.replace(tmp, destino)


# ------------------------------------------------------------------------------------------ utilidades
def preguntar(texto):
    r = os.environ.get("RBU_RESPUESTA")
    if r is None:
        try: r = input(texto)
        except EOFError: r = ""
    else:
        print(texto + r)
    return r.strip().lower() in ("s", "si", "sí", "y", "yes")


def abiertos(raiz):
    """PIDs de programas que usan el Python de esta carpeta (editor, importador), menos este."""
    py = os.path.normcase(os.path.abspath(os.path.join(raiz, "tools", "python")))
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId)|$($_.ExecutablePath)\" }"],
                             capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return None
    yo = {os.getpid(), os.getppid()}
    pids = []
    for l in out.splitlines():
        pid, _, exe = l.partition("|")
        if exe and os.path.normcase(exe).startswith(py + os.sep) and pid.strip().isdigit() and int(pid) not in yo:
            pids.append(int(pid))
    return pids


def lo_tuyo(raiz):
    """Resumen de lo del usuario (para enseñar que sigue ahí)."""
    def n(rel, f=lambda x: True):
        p = os.path.join(raiz, rel)
        return len([x for x in os.listdir(p) if f(x)]) if os.path.isdir(p) else 0
    return {"proyectos": n("tools/proyectos", lambda x: x.upper().startswith("Z")),
            "canciones": n("Canciones"), "zips": n("RELEASES", lambda x: x.lower().endswith(".zip"))}


def comprobar(raiz):
    """¿Arranca el programa? Importa sus piezas principales con el Python de la carpeta. -> (ok, texto)"""
    py = os.path.join(raiz, "tools", "python", "python.exe")
    t = os.path.join(raiz, "tools")
    env = dict(os.environ, HF_HOME=os.path.join(t, "hf"), HF_HUB_OFFLINE="1", PYTHONIOENCODING="utf-8")
    code = "import sys; sys.path.insert(0, sys.argv[1]); import proyecto, importar, inicio, editor, completar; print('ok')"
    try:
        r = subprocess.run([py, "-I", "-c", code, t], cwd=t, capture_output=True, text=True, timeout=300, env=env)
    except Exception as e:
        return False, str(e)
    return r.returncode == 0 and "ok" in r.stdout, (r.stderr or r.stdout).strip()[-1500:]


def restaurar(raiz, resp, nuevos):
    """Deja la carpeta como estaba: vuelve a poner lo guardado en el respaldo y quita lo que se añadió."""
    for r, ds, fs in os.walk(resp):
        for f in fs:
            src = os.path.join(r, f)
            rel = os.path.relpath(src, resp)
            if rel == "_nuevos.txt": continue
            dst = os.path.join(raiz, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    for rel in nuevos:
        try: os.remove(os.path.join(raiz, rel))
        except OSError: pass


# ------------------------------------------------------------------------------------------ principal
def actualizar(raiz, fuente):
    print("ACTUALIZAR Overplugged (tus canciones, proyectos y zips para la Deck no se tocan)\n")
    if os.path.normcase(os.path.abspath(fuente)) == os.path.normcase(os.path.abspath(raiz)):
        print("Has arrastrado esta misma carpeta. Arrastra encima el ZIP nuevo (o la carpeta nueva descomprimida)."); return 1
    try:
        pk = Paquete(fuente)
    except Exception as e:
        print(f"No puedo usar «{os.path.basename(fuente)}»: {e}."); return 1
    vp = os.path.join(raiz, "tools", "VERSION.txt")
    v_aqui = version_de(open(vp, encoding="utf-8").read()) if os.path.exists(vp) else None
    v_nueva = pk.version
    print(f"Esta carpeta:  versión {vtxt(v_aqui)}")
    print(f"Lo arrastrado: versión {vtxt(v_nueva)}\n")
    if v_aqui and (v_nueva is None or v_nueva < v_aqui):
        print("OJO: lo que has arrastrado es MÁS ANTIGUO que esta carpeta.")
        print("Si querías actualizar una carpeta vieja: copia este «Actualizar.bat» DENTRO de la carpeta vieja y")
        print("arrastra encima la nueva (o su zip).")
        if not preguntar("¿Seguro que quieres poner la versión antigua aquí? (S/N): "): return 1

    # programa abierto
    pids = abiertos(raiz)
    if pids:
        print(f"\nEl programa está abierto ({len(pids)} ventana(s): editor o importación). Ciérralo (la ventana negra) y "
              "vuelve a arrastrar el paquete."); return 1
    if pids is None:
        print("(no he podido comprobar si el editor está abierto: asegúrate de que está cerrado)\n")

    # qué cambia
    print("Comparando ficheros…", flush=True)
    cambian, nuevos = [], []
    for rel, (tam, _) in sorted(pk.ficheros.items()):
        dst = os.path.join(raiz, rel)
        if not os.path.exists(dst): nuevos.append(rel); continue
        if os.path.getsize(dst) != tam or crc_fichero(dst) != pk.crc(rel): cambian.append(rel)
    sobran = [b for b in BATS_VIEJOS if os.path.exists(os.path.join(raiz, b)) and b not in pk.ficheros]
    if not cambian and not nuevos and not sobran:
        print("\nYa está al día: no hay nada que cambiar."); return 0
    todo = cambian + nuevos
    grupo = lambda r: ("Python y librerías" if r.startswith("tools/python/") else "modelos" if r.startswith(("tools/modelos/", "tools/hf/"))
                       else "plugin" if r.startswith("MAIN PLUGIN/") else "programa")
    cuenta = {}
    for r in todo: cuenta[grupo(r)] = cuenta.get(grupo(r), 0) + 1
    mb = sum(pk.ficheros[r][0] for r in todo) / 1e6
    tuyo = lo_tuyo(raiz)
    print(f"\nSe van a cambiar {len(cambian)} ficheros y añadir {len(nuevos)} ({mb:.0f} MB): "
          + ", ".join(f"{k} {v}" for k, v in cuenta.items()))
    if sobran: print("Se quita lo que ya no se usa: " + ", ".join(sobran))
    print(f"NO se tocan tus cosas: {tuyo['proyectos']} canciones en el editor, {tuyo['canciones']} archivos en «Canciones», "
          f"{tuyo['zips']} zips en RELEASES, tu plantilla del DLC y lo descargado (tarjeta gráfica, RoFormer).")
    libre = shutil.disk_usage(raiz).free
    if libre < mb * 2.2e6 + 100e6:
        print(f"\nNo hay sitio en el disco (hacen falta ~{mb * 2.2 / 1000:.1f} GB, quedan {libre / 1e9:.1f} GB)."); return 1
    if not preguntar(f"\n¿Actualizar de {vtxt(v_aqui)} a {vtxt(v_nueva)}? (S/N): "):
        print("No se ha cambiado nada."); return 1

    # respaldo de lo que se sustituye (se guardan los 2 últimos)
    base_r = os.path.join(raiz, "tools", "_respaldo")
    resp = os.path.join(base_r, time.strftime("%Y%m%d_%H%M%S") + "_" + vtxt(v_aqui).split(" ")[0])
    os.makedirs(resp, exist_ok=True)
    print("\nGuardando copia de lo que se cambia…", flush=True)
    for rel in cambian + sobran:
        d = os.path.join(resp, rel); os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(os.path.join(raiz, rel), d)
    open(os.path.join(resp, "_nuevos.txt"), "w", encoding="utf-8").write("\n".join(nuevos))
    viejos = sorted(os.listdir(base_r))[:-2]
    for v in viejos: shutil.rmtree(os.path.join(base_r, v), ignore_errors=True)

    # copiar
    pend = os.path.join(raiz, "tools", "_pendiente")
    shutil.rmtree(pend, ignore_errors=True)
    pendiente = False
    print("Copiando…", flush=True)
    hecho, ultimo = 0, 0
    try:
        for rel in todo:
            if rel.startswith("tools/python/"):
                pk.copiar_a(rel, os.path.join(pend, "python", rel[len("tools/python/"):])); pendiente = True
            elif rel == ESTE_BAT:
                pk.copiar_a(rel, os.path.join(pend, ESTE_BAT))
            else:
                pk.copiar_a(rel, os.path.join(raiz, rel))
            hecho += 1
            pc = int(100 * hecho / len(todo))
            if pc >= ultimo + 20: ultimo = pc - pc % 20; print(f"  {ultimo} %", flush=True)
        for b in sobran: os.remove(os.path.join(raiz, b))
        for c in CARPETAS_VACIAS: os.makedirs(os.path.join(raiz, c), exist_ok=True)
    except Exception as e:
        print(f"\nFALLO al copiar ({e}). Dejo la carpeta como estaba…")
        shutil.rmtree(pend, ignore_errors=True)
        restaurar(raiz, resp, nuevos)
        return 1
    if pendiente:
        print("Falta poner los ficheros de Python (se hace al cerrar este programa)…", flush=True)
        return 3                                          # el .bat hace robocopy y llama a --comprobar
    return fin(raiz, resp, nuevos, v_nueva)


def fin(raiz, resp, nuevos, v_nueva):
    print("Comprobando que el programa arranca…", flush=True)
    ok, txt = comprobar(raiz)
    if not ok:
        print("\nEl programa nuevo NO arranca:\n" + txt + "\n\nDejo la carpeta como estaba…")
        # lo que esperaba en _pendiente (el .bat nuevo) tampoco se pone: el .bat lo pondría al final si sigue ahí
        shutil.rmtree(os.path.join(raiz, "tools", "_pendiente"), ignore_errors=True)
        try:
            restaurar(raiz, resp, nuevos)
            print("Restaurado. Pásale a quien te mandó el paquete el texto de arriba.")
        except Exception as e:
            print(f"No he podido restaurarlo todo ({e}): copia el contenido de\n  {resp}\nencima de esta carpeta.")
        return 1
    tuyo = lo_tuyo(raiz)
    print(f"\nLISTO: actualizado a la versión {vtxt(v_nueva)}.")
    print(f"Tus cosas siguen ahí: {tuyo['proyectos']} canciones en el editor, {tuyo['zips']} zips en RELEASES.")
    print("Ya puedes abrir «Abrir Overplugged.bat» como siempre.")
    return 0


def ruta_arrastrada():
    """Como importar.ruta_arrastrada: la ruta arrastrada sale de %cmdcmdline% (RBU_CMDLINE) para que «&» o «^» en el
    nombre no la corten. -> ruta o None."""
    linea, bat = os.environ.get("RBU_CMDLINE", ""), os.environ.get("RBU_BAT", "")
    if not linea or not bat: return None
    i = linea.lower().find(bat.lower())
    if i < 0: return None
    resto = linea[i + len(bat):]
    if resto.startswith('"'): resto = resto[1:]
    resto = resto.strip()
    if resto.endswith('"') and resto.count('"') % 2 == 1: resto = resto[:-1].rstrip()
    if not resto: return None
    if resto.startswith('"'):
        j = resto.find('"', 1)
        r = resto[1:j] if j > 0 else resto[1:]
    else:
        r = resto.split(" ")[0]
    return r if os.path.exists(r) else None


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--carpeta", required=True, help="la carpeta portátil que se actualiza")
    ap.add_argument("--comprobar", action="store_true", help="(lo usa el .bat) terminar tras poner los ficheros de Python")
    ap.add_argument("fuente", nargs="?")
    a = ap.parse_args()
    raiz = os.path.abspath(a.carpeta)
    if not os.path.isdir(os.path.join(raiz, "tools")):
        print("Esta carpeta no parece la de Overplugged (no tiene «tools»)."); return 1
    if a.comprobar:
        base_r = os.path.join(raiz, "tools", "_respaldo")
        resp = os.path.join(base_r, sorted(os.listdir(base_r))[-1])
        nuevos = [l for l in open(os.path.join(resp, "_nuevos.txt"), encoding="utf-8").read().splitlines() if l]
        vp = os.path.join(raiz, "tools", "VERSION.txt")
        return fin(raiz, resp, nuevos, version_de(open(vp, encoding="utf-8").read()) if os.path.exists(vp) else None)
    fuente = ruta_arrastrada() or a.fuente
    if not fuente:
        print("Arrastra encima de «Actualizar.bat» el ZIP nuevo (o la carpeta nueva ya descomprimida).")
        print("¿Tienes una carpeta antigua sin este archivo? Copia «Actualizar.bat» dentro de ella y arrastra encima el nuevo.")
        return 1
    return actualizar(raiz, fuente)


if __name__ == "__main__":
    sys.exit(main())
