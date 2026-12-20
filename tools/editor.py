"""EDITOR DE PARTITURAS (servidor local) — abre http://127.0.0.1:8765 en el navegador.

Lee los proyectos que deja el importador (<NOMBRE>/proyecto.json + <NOMBRE>/wav/*.wav, junto a los .bat).
Al guardar: copia de seguridad del proyecto anterior (<NOMBRE>/historial/), compila el .rbu con proyecto.py,
pasa las comprobaciones del importador, actualiza la carpeta final y el zip para la Deck (y el laboratorio si ya estaba).
El audio no se toca: solo cambia el .rbu.

Uso: venv-ai\\Scripts\\python.exe editor.py [--puerto 8765] [--no-abrir]
"""
import os, re, sys, json, time, shutil, argparse, threading, webbrowser, traceback, copy
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import proyecto as P
import importar as I
import chart2rbu as C
import inicio as INI
try:
    import desde_juego as DJ                      # canciones ya compiladas para el juego (2026-12-09)
except ImportError:
    DJ = None

BUILD = I.CANCIONES                    # carpetas Z<NOMBRE> junto a los .bat
HTML = os.path.join(HERE, "editor.html")
LOCK = threading.Lock()


def nombre_ok(n):
    return bool(n) and n.isalnum() and n.upper().startswith("Z") and os.path.exists(os.path.join(BUILD, n, "proyecto.json"))


def canciones():
    out = []
    for n in sorted(os.listdir(BUILD)):
        pj = os.path.join(BUILD, n, "proyecto.json")
        if os.path.exists(pj):
            try:
                d = json.load(open(pj, encoding="utf-8"))
                out.append({"nombre": n, "titulo": d.get("titulo", n), "artista": d.get("artista", ""),
                            "modificado": os.path.getmtime(pj), "mb": round(tam_carpeta(os.path.join(BUILD, n)) / 1e6)})
            except Exception:
                pass
    return sorted(out, key=lambda x: -x["modificado"])


def tam_carpeta(d):
    t = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            try: t += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return t


# ---- BORRAR un proyecto terminado (usuario, 2026-11-28: papelera para no llenar la lista). Se borra la carpeta del
# proyecto (partitura editable, pistas, historial: lo que ocupa). Se quedan el zip de RELEASES / PARA LA DECK y la copia
# del laboratorio (la canción terminada sigue para la PSP). Su carpeta de origen no se toca, pero se oculta de «sin
# importar» con archivadas.json para que no vuelva a la lista.
ARCHIVADAS = os.path.join(BUILD, "archivadas.json")


def archivadas():
    try: return set(json.load(open(ARCHIVADAS, encoding="utf-8")))
    except Exception: return set()


def borrar(n):
    d = os.path.join(BUILD, n)
    origen = None
    try: origen = json.load(open(os.path.join(d, "importacion.json"), encoding="utf-8")).get("origen")
    except Exception: pass
    mb = tam_carpeta(d) / 1e6
    shutil.rmtree(d)
    quitado = borrar_origen(origen, n) if origen else []
    if origen and not quitado:                    # origen fuera de Canciones (o compartido): no se toca, solo se oculta
        a = archivadas(); a.add(os.path.normcase(os.path.abspath(origen)))
        json.dump(sorted(a), open(ARCHIVADAS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[{time.strftime('%H:%M:%S')}] borrado el proyecto {n} ({mb:.0f} MB)"
          + (f"; y de Canciones: {', '.join(os.path.basename(x) for x in quitado)}" if quitado else ""), flush=True)
    return {"ok": True, "mb": round(mb), "canciones": [os.path.basename(x) for x in quitado]}


def borrar_origen(origen, n):
    """Usuario, 2026-11-29: al borrar un proyecto se borra también su original de Canciones (si no, sigue en la lista y al
    volver a arrastrarlo salen «Título (2)», «(3)»…). SOLO dentro de Canciones (nunca carpetas del usuario de otro sitio) y
    si ningún otro proyecto sale del mismo original. Paquete rb3con: su carpeta convertida y el paquete. -> [borrados]"""
    raiz = os.path.normcase(os.path.abspath(CANCIONES_DIR))
    dentro = lambda p: (os.path.normcase(os.path.abspath(p)) != raiz
                        and os.path.commonpath([os.path.normcase(os.path.abspath(p)), raiz]) == raiz)
    o = os.path.abspath(origen)
    if not dentro(o) or os.path.normcase(o) in origenes():         # otro proyecto lo usa: no se toca
        return []
    borrar_ = [o]
    marca = os.path.join(o, "_desde_rb3con.txt")
    if os.path.isdir(o) and os.path.exists(marca):
        try:
            paq = open(marca, encoding="utf-8").read().strip()
            if paq and dentro(paq): borrar_.append(os.path.abspath(paq))
        except OSError:
            pass
    hecho = []
    for p in borrar_:
        try:
            if os.path.isdir(p): shutil.rmtree(p); hecho.append(p)
            elif os.path.isfile(p): os.remove(p); hecho.append(p)
        except OSError as e:
            print(f"  no se pudo borrar {p}: {e}", flush=True)
    return hecho


# ------------------------------------------------------------------------------------------ canciones sin importar
# Carpeta de entrada: customs\Canciones (cada canción en su carpeta: notes.mid o notes.chart + audio + song.ini).
# También se miran las carpetas de canciones sueltas en customs\ (donde estaban hasta ahora).
CANCIONES_DIR = os.path.join(I.ROOT, "Canciones")
NO_SON = {"build", "dist", "tools", "lab", "plugin", "backups", "docs", "canciones", "para la deck", "proyectos", "releases", "main plugin", "_convertidas"}
IMPORTS = {}          # carpeta -> {"estado": "importando"/"ok"/"error", "nombre":..., "log": [...]}


def origenes():
    """carpeta de origen (normalizada) -> nombre con el que se importó."""
    o = {}
    for n in os.listdir(BUILD):
        try:
            d = json.load(open(os.path.join(BUILD, n, "importacion.json"), encoding="utf-8"))
            o[os.path.normcase(os.path.abspath(d["origen"]))] = n
        except Exception:
            pass
    return o


def fuentes():
    os.makedirs(CANCIONES_DIR, exist_ok=True)
    out = []; org = origenes(); usados = set(org.values()); arch = archivadas()
    for base in (CANCIONES_DIR, I.ROOT):
        for d in sorted(os.listdir(base)):
            src = os.path.join(base, d)
            if d.lower() in NO_SON: continue
            try:
                import rb3con
            except ImportError:                                    # versión sin el lector de paquetes: no pasa nada
                rb3con = None
            es_audio = (base == CANCIONES_DIR and os.path.isfile(src) and os.path.splitext(d)[1].lower() in I.AUDIO_EXT)
            if es_audio:                                            # audio suelto (subido desde el navegador o dejado ahí)
                titulo, artista = I.titulo_artista_de_fichero(src)
                ini = {"artist": artista or ""}
                ya = org.get(os.path.normcase(os.path.abspath(src)))
            elif base == CANCIONES_DIR and DJ and DJ.es_cancion_juego(src):    # ya compilada para el juego (2026-12-09)
                if os.path.isdir(src) and os.path.exists(os.path.join(src, "_desde_rb3con.txt")): continue
                rb = DJ.info(src)                        # (carpeta del juego, título, artista)
                titulo, artista = (rb[1], rb[2]) if rb else (None, None)
                ini = {"artist": artista or ""}; titulo = titulo or os.path.splitext(d)[0]
                ya = org.get(os.path.normcase(os.path.abspath(src)))
                if not ya and os.path.normcase(os.path.abspath(src)) in arch: continue
                n = ya
                if not n:                                # se queda con su nombre (id del juego = CRC32 del nombre)
                    n0 = (rb[0] if rb else os.path.splitext(d)[0]).upper()
                    n = n0 if re.fullmatch(r"Z[A-Z0-9]{1,18}", n0) else I.nombre_auto(titulo).upper()
                    raiz, k = n[:17], 2                  # ya hay otra con ese nombre: nombre libre (será canción aparte)
                    while n in usados or os.path.exists(os.path.join(BUILD, n)):
                        n = f"{raiz}{k}"; k += 1
                    usados.add(n)
                out.append({"carpeta": src, "titulo": titulo, "artista": ini["artist"], "nombre": n,
                            "importada": bool(ya), "tipo": "juego", "estado": IMPORTS.get(src, {}).get("estado")})
                continue
            elif rb3con and os.path.isfile(src) and rb3con.es_paquete(src):     # paquete de Rock Band 3 (rb3con), 2026-11-28
                titulo, artista = rb3con.titulo_artista(src)
                titulo = titulo or d; ini = {"artist": artista or ""}
                ya = org.get(os.path.normcase(os.path.abspath(rb3con.carpeta_convertida(src, CANCIONES_DIR))))
            else:
                if not os.path.isdir(src): continue
                if not (os.path.exists(os.path.join(src, "notes.mid")) or os.path.exists(os.path.join(src, "notes.chart"))): continue
                marca = os.path.join(src, "_desde_rb3con.txt")          # carpeta convertida: se lista su paquete
                if os.path.exists(marca) and os.path.exists(open(marca, encoding="utf-8").read().strip()): continue
                ini = I.parse_ini(os.path.join(src, "song.ini"))
                titulo = ini.get("name", d)
                ya = org.get(os.path.normcase(os.path.abspath(src)))
            clave = rb3con.carpeta_convertida(src, CANCIONES_DIR) if rb3con and os.path.isfile(src) and not es_audio else src
            if not ya and os.path.normcase(os.path.abspath(clave)) in arch: continue     # proyecto borrado con la papelera
            n = ya or I.nombre_auto(titulo).upper()
            if not ya:                                   # nombre libre (no pisar otra canción con el mismo título)
                raiz, k = n[:17], 2
                while n in usados or os.path.exists(os.path.join(BUILD, n)):
                    n = f"{raiz}{k}"; k += 1
                usados.add(n)
            out.append({"carpeta": src, "titulo": titulo, "artista": ini.get("artist", ""), "nombre": n,
                        "importada": bool(ya), "tipo": "audio" if es_audio else ("rb3con" if os.path.isfile(src) else "carpeta"),
                        "estado": IMPORTS.get(src, {}).get("estado")})
    return out


def importar_bg(src, nombre, opc=None):
    """opc (desde la pantalla de inicio): exigencia 0,5-1,5, separador roformer|demucs, crear_pistas si|no,
    categoria 0..6, circulos {band|guitar|bass|drums|vocals: 0..6}."""
    import subprocess
    opc = opc or {}
    st = IMPORTS[src] = {"estado": "importando", "log": [], "nombre": nombre, "t0": time.time()}
    extra = []
    try:
        ex = float(opc.get("exigencia", 1.0))
        if 0.5 <= ex <= 1.5: extra += ["--exigencia", f"{ex:.2f}"]
    except (TypeError, ValueError):
        pass
    if opc.get("separador") in ("demucs", "roformer"): extra += ["--separador", opc["separador"]]
    sz = opc.get("sencillez") or {}
    if isinstance(sz, dict):
        try:
            d = ",".join(f"{k}={int(v)}" for k, v in sz.items() if k in I.ORDER and int(v))
            if d: extra += ["--dificultad", d]
        except (TypeError, ValueError):
            pass
    try:                                          # categoría 0..6 (None = la de la canción)
        cat = opc.get("categoria")
        if cat is not None and 0 <= int(cat) <= 6: extra += ["--categoria", str(int(cat) + 1)]
    except (TypeError, ValueError):
        pass
    try:                                          # género 0..19 (None = el de la canción)
        g = opc.get("genero")
        if g is not None and 0 <= int(g) <= 19: extra += ["--genero", str(int(g))]
    except (TypeError, ValueError):
        pass
    try:                                          # época 0..4 (None = la de la canción)
        e = opc.get("epoca")
        if e is not None and 0 <= int(e) <= 4: extra += ["--epoca", str(int(e))]
    except (TypeError, ValueError):
        pass
    ci = opc.get("circulos") or {}                # círculos 0..6 por pista (los que falten: los de la canción)
    if isinstance(ci, dict):
        try:
            d = ",".join(f"{k}={int(v)}" for k, v in ci.items() if k in I.CIRC_IDX and v is not None and 0 <= int(v) <= 6)
            if d: extra += ["--circulos", d]
        except (TypeError, ValueError):
            pass
    try:                                          # inicio de la vista previa (s)
        pv = opc.get("preview_s")
        if pv is not None and float(pv) >= 0: extra += ["--preview-inicio", f"{float(pv):.2f}"]
    except (TypeError, ValueError):
        pass
    extra += ["--crear-pistas", "no" if opc.get("crear_pistas") is False else "si"]
    py = I.VPY                                    # venv o el Python portátil
    env = dict(os.environ); env["PYTHONIOENCODING"] = "utf-8"; env["PYTHONUNBUFFERED"] = "1"
    try:                                          # «Uso del procesador»: 100 = sin límite (importar.limitar_cpu)
        if int(opc.get("cpu", 100)) in (25, 50, 75): env["RBU_CPU"] = str(int(opc["cpu"]))
    except (TypeError, ValueError):
        pass
    p = subprocess.Popen([py, os.path.join(HERE, "importar.py"), src, "--lab", "--nombre", nombre] + extra, stdout=subprocess.PIPE,
                         stdin=subprocess.DEVNULL,                     # sin consola: el importador no pregunta (ni se queda esperando)
                         stderr=subprocess.STDOUT, env=env, text=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for line in p.stdout:
        line = line.rstrip(); st["ult"] = time.time()
        m = re.search(r"(\d+)%\|", line)                  # barras de progreso: aparte, que no echen del log los pasos (2026-12-02)
        if m: st["pct"] = int(m.group(1)); continue
        if not line.strip(): continue
        if line.startswith("== "): st["pct"] = None; st["paso"] = line[3:]
        st["log"].append(line); st["log"] = st["log"][-200:]
    p.wait()
    st["estado"] = "ok" if p.returncode == 0 else "error"
    print(f"[{time.strftime('%H:%M:%S')}] importación {os.path.basename(src)}: {st['estado']}", flush=True)


def audio_s(n):
    try:
        return json.load(open(os.path.join(BUILD, n, "importacion.json"), encoding="utf-8"))["audio_s"]
    except Exception:
        import wave
        with wave.open(os.path.join(BUILD, n, "wav", "drums.wav")) as w:
            return w.getnframes() / w.getframerate()


# ------------------------------------------------------------------------------------------ secciones
# Las de la canción de origen (Clone Hero: [Events] «section X» del .chart o [section X] / [prc_x] en la pista
# EVENTS del .mid), en ticks 480. Si el proyecto ya guarda las suyas («secciones»), mandan esas.
SEC_ES = {"intro": "Intro", "verse": "Estrofa", "chorus": "Estribillo", "prechorus": "Preestribillo", "pre": "Preestribillo",
          "bridge": "Puente", "solo": "Solo", "outro": "Final", "ending": "Final", "end": "Final", "break": "Pausa",
          "breakdown": "Pausa", "interlude": "Interludio", "riff": "Riff", "build": "Subida", "main": "Riff"}


def _bonito(s):
    s = s.strip().strip('"').strip("[]").strip()
    for pre in ("section ", "section_", "prc_"):
        if s.lower().startswith(pre):
            s = s[len(pre):]
    s = s.replace("_", " ").strip()
    m = re.match(r"([A-Za-z]+)(.*)", s)
    if m and m.group(1).lower() in SEC_ES:
        s = SEC_ES[m.group(1).lower()] + m.group(2)
    return (s[:1].upper() + s[1:])[:40] or "Sección"


def secciones(pj):
    if pj.get("secciones"):
        return pj["secciones"]
    src, out = pj.get("origen") or "", []
    try:
        ch, md = os.path.join(src, "notes.chart"), os.path.join(src, "notes.mid")
        if pj.get("formato") == "chart" and os.path.exists(ch):
            _, sec = C.parse_chart(ch)
            for l in sec.get("Events", []):
                m = re.match(r'(\d+)\s*=\s*E\s+"?(.*?)"?\s*$', l)
                if m and m.group(2).lower().startswith("section"):
                    out.append([int(round(int(m.group(1)) * 480 / pj.get("res", 192))), _bonito(m.group(2))])
        elif os.path.exists(md):
            import mido
            mid = mido.MidiFile(md, clip=True)
            for tr in mid.tracks:
                if tr.name.strip().upper() != "EVENTS":
                    continue
                t = 0
                for msg in tr:
                    t += msg.time
                    if msg.type in ("text", "marker") and re.match(r"\[?(section|prc_)", msg.text.strip().lower()):
                        out.append([int(round(t * 480 / mid.ticks_per_beat)), _bonito(msg.text)])
    except Exception:
        traceback.print_exc()
    return sorted(out)


def cargar(n):
    pj = json.load(open(os.path.join(BUILD, n, "proyecto.json"), encoding="utf-8"))
    try: P.separar_colas(pj)                       # el editor enseña lo mismo que llegará al juego (hueco tras las largas)
    except Exception: pass
    return {"nombre": n, "proyecto": pj, "mapa": P.mapa_tiempo(pj), "audio_s": audio_s(n), "secciones": secciones(pj),
            "max_dens": I.MAX_DENS, "pistas": [k for k in I.ORDER if os.path.exists(os.path.join(BUILD, n, "wav", k + ".wav"))]}


def guardar(n, pj):
    work = os.path.join(BUILD, n)
    with LOCK:
        try: P.separar_colas(pj)                   # lo guardado = lo compilado (hueco tras las notas largas)
        except Exception: pass
        if os.path.exists(os.path.join(work, n + ".ATM")):
            P.poner_fin_audio(pj, os.path.join(work, n + ".ATM"))      # (el volumen no cambia la duración)
        # 1. compilar ANTES de tocar nada: si falla, no se pierde el proyecto anterior
        data, avisos_c, end_ms = P.compilar(copy.deepcopy(pj))
        tmp = os.path.join(work, n + ".rbu.tmp")
        open(tmp, "wb").write(data)
        rbu = I.leer_rbu(tmp)                                        # relee lo escrito: formato coherente
        inf = I.Informe()
        inf.lineas = []
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            ok = I.comprobar_rbu(rbu, audio_s(n), inf)
        if not ok:
            os.remove(tmp)
            return {"ok": False, "errores": inf.errores, "avisos": avisos_c + inf.avisos, "lineas": inf.lineas}
        # 2. historial + proyecto + .rbu
        hist = os.path.join(work, "historial")
        os.makedirs(hist, exist_ok=True)
        old = os.path.join(work, "proyecto.json")
        try: prev_antes = json.load(open(old, encoding="utf-8")).get("preview_s")
        except Exception: prev_antes = None
        if os.path.exists(old):
            base = time.strftime("proyecto_%Y%m%d_%H%M%S"); k = 0
            while os.path.exists(os.path.join(hist, f"{base}{'_' + str(k) if k else ''}.json")):
                k += 1
            shutil.copy(old, os.path.join(hist, f"{base}{'_' + str(k) if k else ''}.json"))
        json.dump(pj, open(old + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        os.replace(old + ".tmp", old)
        os.replace(tmp, os.path.join(work, n + ".rbu"))
        # 3. carpeta final, zip y laboratorio
        import estrellas                               # los cortes de estrellas dependen de las notas: recalcular
        final = os.path.join(work, "final", n)
        destinos = []; fx_avisos = []
        prev = None
        atm = None
        vol = float(pj.get("volumen_db") or 0)
        if abs(vol - volumen_aplicado(n)) > 1e-6:          # volumen en el juego cambiado: se recodifica el audio
            try:
                atm = rehacer_audio(n, vol)
            except Exception as e:
                traceback.print_exc()
                fx_avisos.append(f"no se pudo cambiar el volumen (el audio sigue como estaba): {e}")
        if (pj.get("preview_s") is not None and pj.get("preview_s") != prev_antes) or (atm and pj.get("preview_s") is not None):
            try:
                prev = rehacer_preview(n, float(pj["preview_s"]), 10 ** (volumen_aplicado(n) / 20))
            except Exception as e:
                fx_avisos.append(f"no se pudo rehacer la vista previa: {e}")
        if os.path.isdir(final):
            if prev: shutil.copy(prev, os.path.join(final, os.path.basename(prev)))
            if atm: shutil.copy(atm, os.path.join(final, n + ".ATM"))
            shutil.copy(os.path.join(work, n + ".rbu"), os.path.join(final, n + ".rbu"))
            estrellas.escribir(os.path.join(final, "BEATMATCH.STR.EDAT"), pj)
            fx_avisos += efectos(os.path.join(final, "BEATMATCH.STR.EDAT"), pj)
            destinos.append(I.empaquetar(n, final))
        lab = os.path.join(I.LAB_MUSIC, n)
        if os.path.isdir(lab):
            shutil.copy(os.path.join(work, n + ".rbu"), os.path.join(lab, n + ".rbu"))
            if prev: shutil.copy(prev, os.path.join(lab, os.path.basename(prev)))
            if atm: shutil.copy(atm, os.path.join(lab, n + ".ATM"))
            if os.path.exists(os.path.join(lab, "BEATMATCH.STR.EDAT")):
                estrellas.escribir(os.path.join(lab, "BEATMATCH.STR.EDAT"), pj)
                fx_avisos += efectos(os.path.join(lab, "BEATMATCH.STR.EDAT"), pj)
            destinos.append("laboratorio")
        return {"ok": True, "avisos": avisos_c + inf.avisos + sorted(set(fx_avisos)), "errores": [], "lineas": inf.lineas,
                "destinos": destinos, "final_s": end_ms / 1000, "hora": time.strftime("%H:%M:%S")}


# ------------------------------------------------------------------------------------------ volumen en el juego
# (usuario 2026-12-08) pj["volumen_db"]: cuánto se sube o baja TODO el audio de la canción respecto a como lo dejó el
# importador (wav/*.wav no se tocan). Al guardar, si cambia, se recodifican las 5 pistas ATRAC3 y el .ATM (~medio minuto).
# Lo aplicado queda en <canción>/volumen_aplicado.txt (solo se escribe si el .ATM nuevo salió bien).
PICO_AVISO = I.PICO_SUMA           # pico de la suma por encima de esto: el códec lo sube y en el juego satura («pop»)


def volumen_aplicado(n):
    try: return float(open(os.path.join(BUILD, n, "volumen_aplicado.txt")).read().strip() or 0)
    except (OSError, ValueError): return 0.0


_VOL_INFO = {}


def volumen_info(n):
    """Medida de la suma de las pistas TAL COMO ESTÁN en wav/ (sin volumen_db): sonoridad (dB, como
    importar.ganancia_juego) y pico. El navegador calcula con eso lo que pasaría con cada valor del deslizador."""
    import numpy as np, soundfile as sf
    fs = [os.path.join(BUILD, n, "wav", k + ".wav") for k in I.ORDER]
    fs = [f for f in fs if os.path.exists(f)]
    if not fs: return {"ok": False, "error": "la canción no tiene pistas de audio"}
    clave = (n, tuple(os.path.getmtime(f) for f in fs))
    if clave not in _VOL_INFO:
        s = None
        for f in fs:
            y, sr = sf.read(f, always_2d=True, dtype="float64"); y = y.mean(1)
            if s is None: s = y
            else:
                m = max(len(s), len(y)); s = np.pad(s, (0, m - len(s))) + np.pad(y, (0, m - len(y)))
        pico = float(np.max(np.abs(s))); m = len(s) // 17640
        if m < 1 or pico < 1e-4: db = -99.0
        else:
            e = np.sqrt((s[:m * 17640].reshape(m, 17640) ** 2).mean(1))
            db = float(20 * np.log10(np.sqrt((e[e > e.max() * .1] ** 2).mean())))
        _VOL_INFO.clear(); _VOL_INFO[clave] = {"sonoridad": round(db, 2), "pico": round(pico, 4)}
    return {"ok": True, **_VOL_INFO[clave], "oficial": I.SONORIDAD, "pico_max": PICO_AVISO, "aplicado": volumen_aplicado(n)}


def rehacer_audio(n, db):
    """5 pistas wav × 10^(db/20) -> ATRAC3 -> <canción>/<n>.ATM (como el paso 6 del importador). -> ruta del .ATM."""
    import numpy as np, soundfile as sf, subprocess
    from concurrent.futures import ThreadPoolExecutor
    work = os.path.join(BUILD, n); tmp = os.path.join(work, "at3_volumen")
    os.makedirs(tmp, exist_ok=True)
    g = 10 ** (db / 20); t0 = time.time()
    ref = os.path.join(I.HERE, "ref_header.at3")

    def uno(k):
        y, sr = sf.read(os.path.join(work, "wav", k + ".wav"), dtype="float64")
        w = os.path.join(tmp, k + ".wav")
        sf.write(w, np.clip(y * g, -1, 1), sr, subtype="PCM_16")
        I.run([I.ATRACDENC, "-e", "atrac3", "-i", w, "-o", os.path.join(tmp, k + "_lp2.at3")])
        I.run([sys.executable, "-I", os.path.join(I.HERE, "atm.py"), "at3mono", os.path.join(tmp, k + "_lp2.at3"), ref,
               os.path.join(tmp, k + ".at3")])
        return k
    try:
        with ThreadPoolExecutor(5) as ex: list(ex.map(uno, I.ORDER))
        dst = os.path.join(work, n + ".ATM")
        I.run([sys.executable, "-I", os.path.join(I.HERE, "atm.py"), "build"]
              + [os.path.join(tmp, k + ".at3") for k in I.ORDER] + [dst + ".tmp"])
        os.replace(dst + ".tmp", dst)
    except SystemExit as e:                               # I.run sale con SystemExit si falla un programa
        raise RuntimeError(str(e)[:400])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    open(os.path.join(work, "volumen_aplicado.txt"), "w").write(f"{db:.2f}")
    print(f"[{time.strftime('%H:%M:%S')}] volumen en el juego de {n}: {db:+.1f} dB ({time.time() - t0:.0f} s)", flush=True)
    return dst


def rehacer_preview(n, st, gan=1.0):
    """Vista previa (30 s desde st) con la suma de las pistas del proyecto (wav/*.wav) × gan (volumen en el juego). -> ruta del .AT3."""
    import numpy as np, soundfile as sf
    mez = None
    for k in I.ORDER:                                  # drums, bass, guitar, vocals, fill
        f = os.path.join(BUILD, n, "wav", k + ".wav")
        if not os.path.exists(f): continue
        y, sr = sf.read(f, always_2d=True, dtype="float64")
        if sr != I.SR: raise ValueError(f"{k}.wav a {sr} Hz")
        if mez is None: mez = y
        else:
            m = max(len(mez), len(y))
            mez = np.pad(mez, ((0, m - len(mez)), (0, 0))) + np.pad(y, ((0, m - len(y)), (0, 0)))
    if mez is None: raise FileNotFoundError("el proyecto no tiene pistas de audio")
    p = I.hacer_preview(mez * gan, st, os.path.join(BUILD, n), n)
    print(f"[{time.strftime('%H:%M:%S')}] vista previa de {n} rehecha desde {st:.1f} s", flush=True)
    return p


def efectos(path, pj):
    """Efectos de imagen del proyecto -> BEATMATCH de la custom (efectos_juego.py). -> avisos (lista)."""
    try:
        import efectos_juego
        efectos_juego.escribir(path, pj.get("efectos", []))
        return []
    except Exception as e:
        traceback.print_exc()
        return [f"no se pudieron escribir los efectos de imagen: {e}"]


def audio_ligero(n, pista):
    """WAV de la pista a 22050 Hz (media de cada 2 muestras), en caché: 4 veces menos que el original y de sobra
    para editar. El juego usa el de 44100 Hz; este solo lo oye el editor."""
    src = os.path.join(BUILD, n, "wav", pista + ".wav")
    dst = os.path.join(BUILD, n, "editor_audio", pista + ".wav")
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        import numpy as np, soundfile as sf
        x, sr = sf.read(src, dtype="float32")
        if x.ndim > 1:
            x = x.mean(axis=1)
        x = x[: len(x) // 2 * 2].reshape(-1, 2).mean(axis=1)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        sf.write(dst, x, sr // 2, subtype="PCM_16")
    return open(dst, "rb").read()


def ia_curva(n, inst):
    """DÓNDE OYE NOTAS LA IA (usuario, 2026-11-30): probabilidad de «empieza nota» del modelo, cuadros de 10 ms, para
    las 4 dificultades -> uint8 (0..255) en base64. Caché en editor_audio/ia_<inst>.u8 (vale mientras no cambien el
    wav ni el modelo elegido); la primera vez ~10 s por instrumento."""
    import base64, numpy as np, completar as CO, transcriptor as T
    wav = os.path.join(BUILD, n, "wav", inst + ".wav")
    if not os.path.exists(wav):
        return {"ok": False, "error": "No está el audio de esa pista"}
    suf = CO.modelo_disponible(inst)
    if suf is None:
        return {"ok": False, "error": "No hay modelo entrenado para ese instrumento"}
    dst = os.path.join(BUILD, n, "editor_audio", f"ia_{inst}.u8")
    clave = f"{os.path.getmtime(wav)}|{suf}|{os.path.getmtime(T.ruta_modelo(inst))}"
    try:
        ok = open(dst + ".clave", encoding="utf-8").read() == clave
    except OSError:
        ok = False
    if ok:
        raw = open(dst, "rb").read()
    else:
        P = CO.prediccion(inst, wav)
        u8 = np.clip(np.round(P[[d * T.NOUT for d in range(4)]] * 255), 0, 255).astype(np.uint8)
        raw = u8.tobytes()
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(raw); open(dst + ".clave", "w", encoding="utf-8").write(clave)
    um = [min(.95, x * T.EXIGENCIA) for x in T.UMBRAL[inst]]
    return {"ok": True, "cuadro_ms": 10, "T": len(raw) // 4, "umbral": um, "datos": base64.b64encode(raw).decode()}


def derivar(pj):
    """Fácil/Medio/Difícil desde el Experto con las reducciones de chart2rbu (mismas que para Clone Hero)."""
    ex = pj["niveles"][3]
    for lv in range(3):
        for k in P.ORDER:
            pj["niveles"][lv][k]["gemas"] = C.reduce_track([{q: v for q, v in g.items() if q != "fijo"} for g in ex[k]["gemas"]], lv)
    P.separar_colas(pj)                                     # hueco tras las notas largas
    return pj


# ------------------------------------------------------------------------------------------ pista suelta de otra partitura
SUELTAS = {}                                                 # ficha -> partitura leída (en memoria; las 4 últimas)


def pista_leer(n, nombre, datos, origen=False):
    import pistas_sueltas as PS, tempfile
    try:
        pj = json.load(open(os.path.join(BUILD, n, "proyecto.json"), encoding="utf-8"))
        if origen:
            src = PS.leer(pj.get("origen") or "")
        else:
            ext = os.path.splitext(nombre)[1].lower()
            with tempfile.TemporaryDirectory() as tmp:
                f = os.path.join(tmp, "p" + (ext if ext in (".chart", ".mid", ".midi") else ".con"))
                with open(f, "wb") as h: h.write(datos)
                src = PS.leer(f)
        d = {"ms": 0.0, "escala": 1.0, "fiable": True} if origen else PS.desfase(src, [os.path.join(BUILD, n, "wav", k + ".wav") for k in I.ORDER])
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": str(e)}
    ficha = f"{time.time():.6f}"
    SUELTAS[ficha] = src
    while len(SUELTAS) > 4: SUELTAS.pop(next(iter(SUELTAS)))
    print(f"[{time.strftime('%H:%M:%S')}] partitura para sacar pistas, {n}: {nombre or 'la original'}; desfase {d}", flush=True)
    return {"ok": True, "ficha": ficha, "titulo": src["titulo"], "desfase": d,
            "partes": [{k: p[k] for k in ("id", "nombre", "tipo", "cuenta")} for p in src["partes"]]}


def pista_convertir(n, b):
    import pistas_sueltas as PS
    src = SUELTAS.get(b.get("ficha"))
    if not src: return {"ok": False, "error": "Vuelve a elegir el fichero (el editor se ha reiniciado)."}
    try:
        pj = b["proyecto"]
        r = PS.convertir(src, b["parte"], b["inst"], pj, float(b.get("ms") or 0), float(b.get("escala") or 1),
                         bool(b.get("reglas", True)), P.mapa_tiempo(pj), fin_ms=audio_s(n) * 1000)
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": str(e)}
    return {"ok": True, **r}


class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                return self.send(200, open(HTML, "rb").read(), "text/html; charset=utf-8")
            if u.path == "/api/canciones":
                return self.send(200, canciones())
            if u.path == "/api/fuentes":
                return self.send(200, fuentes())
            if u.path == "/api/info":
                try: ver = open(os.path.join(HERE, "VERSION.txt"), encoding="utf-8").read().strip()
                except OSError: ver = ""
                return self.send(200, {"portatil": I.PORTATIL, "version": ver, "canciones": INI.CANCIONES_DIR,
                                       "canciones_corto": os.path.relpath(INI.CANCIONES_DIR, os.path.dirname(I.ROOT)),
                                       "releases": I.PARA_DECK, "importando": [
                                           {"carpeta": k, "nombre": v.get("nombre")} for k, v in IMPORTS.items()
                                           if v.get("estado") == "importando"]})
            if u.path == "/api/comprobar":
                return self.send(200, INI.comprobar())
            if u.path == "/api/memsticks":
                return self.send(200, INI.memsticks())
            if u.path == "/api/releases":
                return self.send(200, INI.releases(q.get("ms", [""])[0] or None))
            if u.path == "/api/importar_estado":
                src = q.get("carpeta", [""])[0]
                st = IMPORTS.get(src, {})
                return self.send(200, {"estado": st.get("estado"), "log": st.get("log", [])[-12:], "nombre": st.get("nombre"),
                                       "pct": st.get("pct"), "paso": st.get("paso"),
                                       "callado": round(time.time() - st.get("ult", st.get("t0", time.time()))),
                                       "s": round(time.time() - st.get("t0", time.time()))})
            if u.path == "/api/volumen":
                n = q.get("n", [""])[0]
                if not nombre_ok(n):
                    return self.send(404, {"error": "no existe"})
                try: return self.send(200, volumen_info(n))
                except Exception as e: return self.send(200, {"ok": False, "error": str(e)})
            if u.path == "/api/proyecto":
                n = q.get("n", [""])[0]
                if not nombre_ok(n):
                    return self.send(404, {"error": "no existe"})
                return self.send(200, cargar(n))
            if u.path == "/api/ia_curva":
                n, k = q.get("n", [""])[0], q.get("inst", [""])[0]
                if not nombre_ok(n) or k not in P.ORDER:
                    return self.send(404, {"error": "no existe"})
                r = ia_curva(n, k)
                print(f"[{time.strftime('%H:%M:%S')}] IA curva {n} {k}: {'ok' if r.get('ok') else r.get('error')}", flush=True)
                return self.send(200, r)
            if u.path.startswith("/audio/"):
                _, _, n, pista = u.path.split("/", 3)
                pista = pista.replace(".wav", "")
                if not nombre_ok(n) or pista not in I.ORDER:
                    return self.send(404, {"error": "no existe"})
                return self.send(200, audio_ligero(n, pista), "audio/wav")
            return self.send(404, {"error": "no existe"})
        except Exception as e:
            traceback.print_exc()
            return self.send(500, {"error": str(e)})

    def do_POST(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        try:
            if u.path == "/api/subir":                     # un fichero (cuerpo binario) de lo que se arrastra al navegador
                tam = int(self.headers.get("Content-Length", 0))
                dest = INI.subir(q.get("id", [""])[0], q.get("ruta", [""])[0], self.rfile, tam)
                return self.send(200, {"ok": True, "destino": dest})
            if u.path == "/api/pista_leer":                # .chart / .mid / rb3con del que sacar una pista suelta
                datos = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                n = q.get("n", [""])[0]
                if not nombre_ok(n):
                    return self.send(404, {"error": "no existe"})
                return self.send(200, pista_leer(n, q.get("f", [""])[0], datos, q.get("origen", [""])[0] == "1"))
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
            if u.path == "/api/guardar":
                n = q.get("n", [""])[0]
                if not nombre_ok(n):
                    return self.send(404, {"error": "no existe"})
                r = guardar(n, body)
                print(f"[{time.strftime('%H:%M:%S')}] guardado {n}: {'OK' if r['ok'] else 'ERRORES'}", flush=True)
                return self.send(200, r)
            if u.path == "/api/importar":
                src = body.get("carpeta", "")
                f = next((f for f in fuentes() if os.path.normcase(f["carpeta"]) == os.path.normcase(src)), None)
                if not f:
                    if os.path.isdir(src):
                        return self.send(200, {"ok": False, "error": "Esa carpeta no tiene partitura (notes.mid o notes.chart). "
                                               "Si solo tienes el audio, arrastra el mp3 (u ogg, flac, wav) solo."})
                    return self.send(200, {"ok": False, "error": "No sé importar eso: arrastra un audio (mp3, ogg, flac, wav), "
                                           "la carpeta de una canción de Clone Hero / Rock Band, un paquete rb3con o una canción ya hecha para el "
                                           "juego (carpeta Z… con su .rbu y su .ATM, o su .zip)."})
                src = f["carpeta"]
                if IMPORTS.get(src, {}).get("estado") == "importando":
                    return self.send(200, {"ok": True, "carpeta": src, "nombre": f["nombre"]})
                otra = next((v for v in IMPORTS.values() if v.get("estado") == "importando"), None)
                if otra:
                    return self.send(200, {"ok": False, "error": f"Ya se está importando otra canción ({otra.get('nombre')}). "
                                           "Espera a que termine: dos a la vez irían mucho más lentas."})
                threading.Thread(target=importar_bg, args=(src, f["nombre"], body.get("opciones")), daemon=True).start()
                return self.send(200, {"ok": True, "carpeta": src, "nombre": f["nombre"]})
            if u.path == "/api/guardar_carpeta":
                return self.send(200, INI.guardar_carpeta(body.get("ruta", "")))
            if u.path == "/api/pasar":
                r = INI.pasar(body.get("memstick", ""), body.get("zips", []))
                if r.get("ok"):
                    print(f"[{time.strftime('%H:%M:%S')}] pasado a PPSSPP ({r['music']}): {len(r['copiadas'])} nuevas, "
                          f"{len(r['actualizadas'])} actualizadas",
                          flush=True)
                return self.send(200, r)
            if u.path == "/api/ia_generar":
                n = q.get("n", [""])[0]
                if not nombre_ok(n) or body.get("inst") not in P.ORDER:
                    return self.send(404, {"error": "no existe"})
                import completar                            # el MODELO ENTRENADO (sustituye a ia_generar, 2026-11-24)
                wav = os.path.join(BUILD, n, "wav", body["inst"] + ".wav")
                if not os.path.exists(wav):
                    return self.send(200, {"ok": False, "error": "No está el audio de esa pista"})
                pj = body["proyecto"]
                r = completar.generar_editor(pj, P.mapa_tiempo(pj), wav, body["inst"], int(body["nivel"]),
                                             float(body["ms0"]), float(body["ms1"]),
                                             float(body.get("detalle", 1.0)))
                print(f"[{time.strftime('%H:%M:%S')}] IA generar {n} {body['inst']}: {r.get('info') or r.get('error')}", flush=True)
                return self.send(200, r)
            if u.path == "/api/pista_convertir":            # pista suelta de otra partitura (2026-12-02)
                n = q.get("n", [""])[0]
                if not nombre_ok(n) or body.get("inst") not in P.ORDER:
                    return self.send(404, {"error": "no existe"})
                return self.send(200, pista_convertir(n, body))
            if u.path == "/api/borrar":
                n = body.get("nombre", "")
                if not nombre_ok(n):
                    return self.send(404, {"error": "no existe"})
                return self.send(200, borrar(n))
            if u.path == "/api/derivar":
                return self.send(200, derivar(body))
            return self.send(404, {"error": "no existe"})
        except Exception as e:
            traceback.print_exc()
            return self.send(500, {"error": str(e)})


class Servidor(ThreadingHTTPServer):
    """Puerto en exclusiva: HTTPServer pone SO_REUSEADDR y en Windows eso deja que DOS editores escuchen en el mismo
    puerto (visto 2026-11-29: el segundo arrancaba en vez de avisar «ya estaba abierto»)."""
    allow_reuse_address = False

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--no-abrir", action="store_true")
    ap.add_argument("--cancion", help="abrir directamente esta canción (ZNOMBRE)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    larga = I.aviso_ruta_larga()
    if larga: print(larga + "\n", flush=True)
    url = f"http://127.0.0.1:{a.puerto}/" + (f"#{a.cancion}" if a.cancion else "")
    try:
        srv = Servidor(("127.0.0.1", a.puerto), H)
    except OSError:                                # ya hay un editor abierto (otra ventana): se abre ese en el navegador
        print(f"El editor ya estaba abierto (en otra ventana negra). Lo abro en el navegador: {url}", flush=True)
        if not a.no_abrir: webbrowser.open(url)
        return
    print(f"Editor de partituras en {url}  (cierra esta ventana para pararlo)", flush=True)
    if not a.no_abrir:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
