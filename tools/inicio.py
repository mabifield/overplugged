"""PANTALLA DE INICIO del editor: «Comprobar mi PC», subir canciones desde el navegador y «Pasar a PPSSPP».

Lo usa editor.py (rutas /api/comprobar, /api/subir, /api/memsticks, /api/releases, /api/pasar). Nada de esto necesita
consola: pensado para quien no ha usado nunca la herramienta (2026-11-29).
"""
import os, re, sys, json, time, shutil, socket, zipfile, platform, threading, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importar as I

AJUSTES = os.path.join(HERE, "ajustes.json")          # memstick elegida (de este PC: no se comparte)
CANCIONES_DIR = os.path.join(I.ROOT, "Canciones")
VIDEO = re.compile(r"\.(mp4|webm|avi|mkv|mov|m4v|wmv)$", re.I)   # los vídeos de fondo de Clone Hero no hacen falta


def ajustes():
    try:
        return json.load(open(AJUSTES, encoding="utf-8"))
    except Exception:
        return {}


def guardar_ajuste(k, v):
    a = ajustes(); a[k] = v
    try:
        json.dump(a, open(AJUSTES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except OSError:
        pass


# ------------------------------------------------------------------------------------------ comprobar mi PC
_GPU_CACHE = {}


def _gpu():
    """(paquete, explicación) de gpu_pack.elegir(), una vez por sesión (tarda ~1-2 s: pregunta a Windows)."""
    if "r" not in _GPU_CACHE:
        try:
            import gpu_pack as GP
            _GPU_CACHE["r"] = GP.elegir()
        except Exception as e:
            _GPU_CACHE["r"] = (None, f"no se pudo leer la tarjeta gráfica ({e})")
    return _GPU_CACHE["r"]


def _internet(host="github.com", puerto=443, t=4):
    try:
        socket.create_connection((host, puerto), timeout=t).close()
        return True
    except OSError:
        return False


def _gb(b):
    return f"{b / 1e9:.1f}".replace(".", ",") + " GB"


def memsticks():
    """[{ruta, motivo}] de memsticks de PPSSPP que existen en este PC (carpeta con PSP dentro). La elegida antes, primero."""
    vistos, out = set(), []
    elegida = ajustes().get("memstick")
    el = os.path.normcase(os.path.abspath(elegida)) if elegida else None
    cands = ([elegida] if elegida else []) + I.memsticks_ppsspp()
    for base in (I.ROOT, os.path.dirname(I.ROOT)):                  # PPSSPP portátil junto a la herramienta
        try:
            for d in os.listdir(base):
                cands += [os.path.join(base, d, "memstick"), os.path.join(base, d)]
        except OSError:
            pass
    for c in cands:
        if not c: continue
        c = os.path.abspath(c)
        k = os.path.normcase(c)
        conectada = os.path.isdir(os.path.join(c, "PSP"))
        if k in vistos or not (conectada or k == el): continue      # la guardada sale aunque ahora no esté conectada
        vistos.add(k)
        out.append({"ruta": c, "guardada": k == el, "conectada": conectada, "juego": os.path.isdir(os.path.join(c, "PSP", "GAME", "ULES01243")),
                    "plugin": os.path.exists(os.path.join(c, "PSP", "PLUGINS", "rbcustoms", "rbcustoms.prx"))})
    out.sort(key=lambda m: (os.path.normcase(m["ruta"]) != el, not m["juego"]))   # la elegida; luego las que tienen el juego
    return out


def guardar_carpeta(ruta):
    """Botón «Guardar esta carpeta» (usuario, 2026-12-02). Ruta vacía = olvidarla. -> {ok, ruta, error}"""
    if not ruta.strip():
        guardar_ajuste("memstick", None)
        return {"ok": True, "ruta": ""}
    ms, _ = resolver_destino(ruta)
    if not os.path.isdir(os.path.join(ms, "PSP")):
        el = ajustes().get("memstick")
        if not el or os.path.normcase(os.path.abspath(el)) != os.path.normcase(os.path.abspath(ms)):
            return {"ok": False, "error": f"No encuentro la carpeta «PSP» dentro de «{ms}». ¿Está bien escrita y conectada?"}
    guardar_ajuste("memstick", ms)
    return {"ok": ajustes().get("memstick") == ms, "ruta": ms, "error": "No se ha podido escribir en la carpeta del programa."}


def comprobar():
    """Lista de comprobaciones: {id, estado: ok|aviso|mal, titulo, detalle}. Pensado para leerlo sin saber nada."""
    R = []

    def add(i, est, tit, det=""):
        R.append({"id": i, "estado": est, "titulo": tit, "detalle": det})

    # 1. Windows de 64 bits
    if os.name == "nt":
        try:
            build = sys.getwindowsversion().build
        except Exception:
            build = 0
        b64 = platform.machine().upper() in ("AMD64", "X86_64", "ARM64")
        nombre = "Windows 11" if build >= 22000 else "Windows 10" if build >= 10240 else "Windows antiguo"
        if b64 and build >= 10240:
            add("sistema", "ok", f"{nombre} de 64 bits")
        else:
            add("sistema", "mal", f"{nombre}{'' if b64 else ' de 32 bits'}",
                "Hace falta Windows 10 u 11 de 64 bits. En otro sistema puede que no funcione.")
    else:
        add("sistema", "aviso", platform.system(), "Está pensado para Windows 10/11; en otro sistema puede fallar.")

    # 2. ¿sin descomprimir? ¿se puede escribir?
    raiz = os.path.abspath(I.ROOT)
    tmpzip = re.search(r"\\(Temp|tmp)\\[^\\]*\.zip", raiz, re.I) or re.search(r"\\Temp\\Temp\d+_", raiz, re.I)
    escribible = True
    try:
        p = os.path.join(HERE, f".prueba_{os.getpid()}")
        open(p, "w").write("x"); os.remove(p)
    except OSError:
        escribible = False
    if tmpzip:
        add("carpeta", "mal", "La carpeta está SIN DESCOMPRIMIR",
            "Lo has abierto desde dentro del .zip. Cierra esto, haz clic derecho en el .zip > «Extraer todo…» a una "
            "carpeta corta (C:\\RBU o el USB) y ábrelo desde ahí.")
    elif not escribible:
        add("carpeta", "mal", "No se puede escribir en esta carpeta",
            f"{raiz}\nCópiala a un sitio tuyo (C:\\RBU, el USB…). Si está en un CD o en una carpeta protegida no funciona.")
    else:
        larga = I.aviso_ruta_larga()
        if larga:
            add("carpeta", "mal", "La carpeta está en una ruta demasiado larga",
                f"{raiz} ({len(raiz)} letras)\nMuévela a un sitio más corto, por ejemplo C:\\RBU o la raíz del USB.")
        else:
            add("carpeta", "ok", "Carpeta del programa", raiz)

    # 3. tarjeta gráfica
    pk, expl = _gpu()
    falta_pack = False
    if pk:
        import gpu_pack as GP
        if GP.instalado(pk):
            hecho = {}
            try:
                hecho = json.load(open(I.GPU_OK, encoding="utf-8"))
            except Exception:
                pass
            malas = [v for v in hecho.values() if not v.get("ok")]
            if any(v.get("ok") for v in hecho.values()):
                add("gpu", "ok", f"Tarjeta gráfica: {expl}", "Comprobada: separa cada canción en ~1-2 min.")
            elif malas:
                add("gpu", "aviso", f"Tarjeta gráfica: {expl}",
                    f"No pasó la comprobación ({malas[0].get('motivo')}); se usa el procesador (~20-30 min por canción). "
                    "Si tienes prisa, elige «Rápido».")
            else:
                add("gpu", "ok", f"Tarjeta gráfica: {expl}", "Preparada; en la primera canción se comprueba (~3 min, una vez).")
        else:
            falta_pack = True
            add("gpu", "aviso", f"Tarjeta gráfica: {expl}",
                f"En la primera canción se descarga UNA vez lo necesario para usarla ({GP.TAMANO.get(pk if pk in GP.TAMANO else 'amd')}) "
                "y se comprueba que separa igual que el procesador. Luego cada canción tarda ~1-2 min.")
    else:
        add("gpu", "aviso", "Sin aceleración por tarjeta gráfica",
            f"{expl}.\nSe separa con el procesador: con «Preciso» tarda ~20-30 min por canción; con «Rápido», ~2 min "
            "(la guitarra sale algo peor).")

    # 4. separador RoFormer
    rof = os.path.exists(os.path.join(I.PESOS_SEP, I.ROFORMER))
    if rof:
        add("separador", "ok", "Separador de instrumentos (RoFormer) descargado")
    else:
        add("separador", "aviso", "Separador RoFormer: se descarga en la primera canción",
            "Son ~700 MB, una sola vez. Con «Rápido» (Demucs) no hace falta: ya viene incluido.")

    # 5. internet (solo importa si falta algo por descargar)
    if falta_pack or not rof:
        if _internet():
            add("internet", "ok", "Conexión a internet", "Para la descarga de la primera vez.")
        else:
            add("internet", "aviso", "Sin conexión a internet",
                "La primera vez hace falta para descargar " + " y ".join(
                    (["el separador RoFormer"] if not rof else []) + (["lo de la tarjeta gráfica"] if falta_pack else []))
                + ". Mientras tanto puedes importar con «Rápido».")

    # 6. espacio en disco
    try:
        libre = shutil.disk_usage(I.ROOT).free
    except OSError:
        libre = None
    if libre is not None:
        import gpu_pack as GP
        hace = 1.0e9 + (0.8e9 if not rof else 0) + (3.5e9 if falta_pack else 0)
        det = f"Quedan {_gb(libre)} libres. Cada canción ocupa ~150 MB (su proyecto, para poder retocarla)."
        if libre < hace:
            add("disco", "mal", "Poco espacio en el disco", det + f" Hacen falta al menos {_gb(hace)}.")
        elif libre < hace + 3e9:
            add("disco", "aviso", "Espacio en el disco justo", det)
        else:
            add("disco", "ok", f"Espacio en el disco: {_gb(libre)} libres")

    # 7. plantilla del DLC
    pl = I.buscar_plantilla()
    if pl:
        add("plantilla", "ok", "Plantilla del DLC «Constant Motion» encontrada")
    else:
        add("plantilla", "mal", "Falta la plantilla del DLC «Constant Motion» (Dream Theater)",
            "Sin ella no se pueden terminar las canciones. En la memstick de PPSSPP abre PSP\\GAME\\ULES01243\\MUSIC\\"
            f"CONSTANTMOTION y copia el fichero BEATMATCH.STR.EDAT a:\n{os.path.dirname(I.TEMPLATE)}\n"
            "Si juegas en la Steam Deck o en Android, cópialo desde allí (USB, tarjeta SD…). Luego pulsa «Comprobar otra vez».")

    # 8. memstick de PPSSPP (para el botón «Pasar a PPSSPP»)
    ms = memsticks()
    if ms:
        m = ms[0]
        add("memstick", "ok", "PPSSPP en este PC", m["ruta"] + ("" if m["juego"] else "  (ahí no veo canciones de Rock Band Unplugged)")
            + (f"  · y {len(ms) - 1} más" if len(ms) > 1 else ""))
    else:
        add("memstick", "aviso", "No encuentro PPSSPP en este PC",
            "Si juegas en este PC, en PPSSPP mira Ajustes > Sistema > Carpeta de la memstick y escríbela abajo, en "
            "«Pasar a PPSSPP». Si juegas en la Steam Deck o en Android es normal: copia los zips de RELEASES (te explica "
            "cómo «MAIN PLUGIN\\LÉEME»).")
    return R


# ------------------------------------------------------------------------------------------ subir canciones
SUBIDAS = {}          # id de subida -> {"orig": nombre de arriba, "dest": carpeta/fichero en Canciones}
_LOCK = threading.Lock()


def _limpia(parte):
    parte = re.sub(r'[<>:"|?*\x00-\x1f]', "_", parte).strip().rstrip(".")
    return parte or "_"


def subir(id_, ruta, stream, tam):
    """Guarda un fichero subido desde el navegador en Canciones/<lo de arriba>/<ruta>. -> ruta absoluta de lo de arriba."""
    partes = [p for p in re.split(r"[\\/]+", ruta) if p not in ("", ".")]
    if not partes or any(p == ".." for p in partes):
        raise ValueError("ruta no válida")
    partes = [_limpia(p) for p in partes]
    os.makedirs(CANCIONES_DIR, exist_ok=True)
    with _LOCK:
        s = SUBIDAS.get(id_)
        if not s or s["orig"] != partes[0]:
            base, ext = (os.path.splitext(partes[0]) if len(partes) == 1 else (partes[0], ""))
            dest, k = os.path.join(CANCIONES_DIR, partes[0]), 2
            while os.path.exists(dest):                       # no pisar lo que ya hay: «Nombre (2)»
                dest = os.path.join(CANCIONES_DIR, f"{base} ({k}){ext}"); k += 1
            s = SUBIDAS[id_] = {"orig": partes[0], "dest": dest}
    if len(partes) == 1:
        dst = s["dest"]
    else:
        dst = os.path.join(s["dest"], *partes[1:])
    if os.path.commonpath([os.path.abspath(dst), os.path.abspath(CANCIONES_DIR)]) != os.path.abspath(CANCIONES_DIR):
        raise ValueError("ruta no válida")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    falta = tam
    with open(dst, "wb") as f:
        while falta > 0:
            b = stream.read(min(1 << 20, falta))
            if not b: break
            f.write(b); falta -= len(b)
    if falta:
        raise ValueError("subida incompleta")
    return s["dest"]


# ------------------------------------------------------------------------------------------ pasar a PPSSPP
MUSIC_REL = ("PSP", "GAME", "ULES01243", "MUSIC")


def resolver_destino(ruta):
    """Acepta la memstick o cualquier carpeta de su camino hasta MUSIC (...\\PSP\\GAME\\ULES01243\\MUSIC).
    -> (memstick, carpeta MUSIC). La MUSIC no tiene por qué existir aún."""
    p = os.path.abspath(ruta.strip().strip('"'))
    partes = [x.upper() for x in MUSIC_REL]
    for k in range(len(partes), 0, -1):               # ¿acaba en PSP\GAME\ULES01243\MUSIC, ...\ULES01243, ...\GAME o ...\PSP?
        cola, q = [], p
        for _ in range(k):
            cola.insert(0, os.path.basename(q).upper()); q = os.path.dirname(q)
        if cola == partes[:k]:
            return q, os.path.join(q, *MUSIC_REL)
    return p, os.path.join(p, *MUSIC_REL)


def _carpeta_cancion(miembros):
    """La carpeta Z... de un zip de canción (PSP/GAME/ULES01243/MUSIC/<Z...>/...) o None."""
    tops = {tuple(n.replace("\\", "/").split("/")[:5]) for n in miembros}
    if len(tops) != 1: return None
    t = next(iter(tops))
    if len(t) == 5 and [x.upper() for x in t[:4]] == [x.upper() for x in MUSIC_REL] and t[4]: return t[4]
    return None


def _zip_miembros_ok(z):
    out = []
    for n in z.namelist():
        nn = n.replace("\\", "/")
        if nn.endswith("/"): continue
        if not nn.startswith("PSP/") or ".." in nn.split("/") or ":" in nn:
            raise ValueError(f"contenido raro en el zip: {n}")
        out.append(n)
    return out


def _estado_zip(zp, ms):
    """'al_dia' (todo igual en la memstick), 'cambiada' (está, pero distinta) o 'no' (no está)."""
    if not ms: return "no"
    ms = resolver_destino(ms)[0]
    try:
        with zipfile.ZipFile(zp) as z:
            hay = igual = 0
            mi = _zip_miembros_ok(z)
            for n in mi:
                d = os.path.join(ms, *n.split("/"))
                if os.path.exists(d):
                    hay += 1
                    if os.path.getsize(d) == z.getinfo(n).file_size: igual += 1
            if hay == 0: return "no"
            return "al_dia" if igual == len(mi) else "cambiada"
    except Exception:
        return "no"


def releases(ms=None):
    os.makedirs(I.PARA_DECK, exist_ok=True)
    out = []
    for f in sorted(os.listdir(I.PARA_DECK), key=str.lower):
        if f.lower().endswith(".zip") and f != I.PLUGIN_NOMBRE:
            zp = os.path.join(I.PARA_DECK, f)
            out.append({"zip": f, "titulo": f[:-4], "mb": round(os.path.getsize(zp) / 1e6, 1), "estado": _estado_zip(zp, ms)})
    return out


def plugin_zip():
    p = os.path.join(I.PLUGIN_DIR, I.PLUGIN_NOMBRE)
    if not os.path.exists(p):
        try: I.preparar_para_deck()
        except Exception: pass
    return p if os.path.exists(p) else None


def ppsspp_abierto():
    """True si hay un PPSSPP abierto en este PC (al cerrarse reescribe ppsspp.ini y se perdería el cambio)."""
    if os.name != "nt": return False
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, creationflags=0x08000000)
        return "ppsspp" in r.stdout.lower()
    except OSError:
        return False


def ajustes_ppsspp(ms):
    """Deja activados «Plugins» y la red (WLAN, la usa el multijugador) en el ppsspp.ini de esa memstick.
    -> 'ok' (ya estaban o puestos), 'abierto' (PPSSPP abierto: no se toca), 'sin_ini' (PPSSPP aún no lo ha creado)."""
    ini = os.path.join(ms, "PSP", "SYSTEM", "ppsspp.ini")
    if not os.path.isfile(ini): return "sin_ini"
    crudo = open(ini, "rb").read()
    bom = crudo.startswith(b"\xef\xbb\xbf")
    t = crudo.decode("utf-8-sig", errors="replace")
    quiero = {"LoadPlugins": "True", "EnableWlan": "True"}             # LoadPlugins = Ajustes > Sistema > Plugins
    n = t
    for k, v in quiero.items():
        n = re.sub(rf"^{k} = [^\r\n]*", f"{k} = {v}", n, flags=re.M)
    if n == t and all(re.search(rf"^{k} = {v}\s*$", t, re.M) for k, v in quiero.items()): return "ok"
    if ppsspp_abierto(): return "abierto"
    copia = ini + ".antes-de-rbu"
    if not os.path.exists(copia): shutil.copy2(ini, copia)
    with open(ini + ".parcial", "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f: f.write(n)
    os.replace(ini + ".parcial", ini)
    return "ok"


def pasar(ms, zips):
    """Descomprime el plugin y los zips elegidos de RELEASES en la memstick. Vale también la carpeta
    ...\\PSP\\GAME\\ULES01243\\MUSIC (usuario, 2026-11-30). Una canción que ya esté (misma carpeta Z...) se sustituye
    entera: se descomprime al lado y luego se cambia por la vieja. -> {ok, copiadas, actualizadas, plugin, error}"""
    if not ms.strip():
        return {"ok": False, "error": "Escribe la carpeta MUSIC del juego (...\\PSP\\GAME\\ULES01243\\MUSIC)."}
    ms, music = resolver_destino(ms)
    if not os.path.isdir(ms):
        return {"ok": False, "error": f"No existe la carpeta «{ms}»."}
    if not os.path.isdir(os.path.join(ms, "PSP")):
        return {"ok": False, "error": "No encuentro ahí la carpeta «PSP». Pon la carpeta ...\\PSP\\GAME\\ULES01243\\MUSIC "
                                      "de tu memstick (en PPSSPP: Ajustes > Sistema > Carpeta de la memstick)."}
    if not os.path.isdir(os.path.dirname(music)):
        return {"ok": False, "error": f"En esa memstick no está el juego (falta «{os.path.dirname(music)}»). "
                                      "¿Es la de Rock Band Unplugged (ULES01243)?"}
    copiadas, actualizadas, plugin = [], [], False
    pz = plugin_zip()
    todo = ([pz] if pz else []) + [os.path.join(I.PARA_DECK, z) for z in zips]
    for zp in todo:
        if os.path.dirname(os.path.abspath(zp)) not in (os.path.abspath(I.PARA_DECK), os.path.abspath(I.PLUGIN_DIR)) \
                or not os.path.exists(zp):
            return {"ok": False, "error": f"no encuentro {os.path.basename(zp)}"}
        with zipfile.ZipFile(zp) as z:
            mi = _zip_miembros_ok(z)
            zc = None if zp == pz else _carpeta_cancion(mi)
            if zc:                                         # canción: a una carpeta nueva y luego se cambia por la vieja
                os.makedirs(music, exist_ok=True)
                final = os.path.join(music, zc); nueva = final + ".__nueva"
                if os.path.isdir(nueva): shutil.rmtree(nueva)
                for n in mi:
                    d = os.path.join(nueva, *n.replace("\\", "/").split("/")[5:])
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    with z.open(n) as src, open(d, "wb") as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
                habia = os.path.isdir(final)
                if habia: shutil.rmtree(final)
                os.replace(nueva, final)
                (actualizadas if habia else copiadas).append(os.path.basename(zp)[:-4])
                continue
            for n in mi:
                d = os.path.join(ms, *n.replace("\\", "/").split("/"))
                os.makedirs(os.path.dirname(d), exist_ok=True)
                with z.open(n) as src, open(d + ".parcial", "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
                os.replace(d + ".parcial", d)
        if zp == pz: plugin = True
        else: copiadas.append(os.path.basename(zp)[:-4])
    if not ajustes().get("memstick"): guardar_ajuste("memstick", ms)
    red = ajustes_ppsspp(ms)
    return {"ok": True, "memstick": ms, "music": music, "copiadas": copiadas, "actualizadas": actualizadas, "plugin": plugin,
            "ajustes": red}
