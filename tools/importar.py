"""IMPORTADOR DE UN CLIC — carpeta de canción (Rock Band / Clone Hero / YARG) -> canción lista para RBU (rbcustoms).

Acepta:
  * notes.mid  (MIDI de Rock Band, con sus 4 dificultades)            -> rbmid2rbu
  * notes.chart (Clone Hero; batería y voz automáticas desde el audio) -> chart2rbu + autochart
  * audio: pistas separadas (drums*, bass, rhythm, guitar, vocals*, keys, song) o solo la mezcla (song.*);
    lo que falte se separa con Demucs. Formatos: ogg, opus, mp3, wav, flac (decodifica ffmpeg).

Salida:
  <NOMBRE>/final/<NOMBRE>/  BEATMATCH.STR.EDAT + <NOMBRE>.ATM + <NOMBRE>.rbu + <NOMBRE>_PREVIEW.AT3
  PARA LA DECK (RELEASES)/<Título> - <Artista>.zip   lo único que va a la consola (PSP/GAME/ULES01243/MUSIC/<NOMBRE>/...),
                                          con el plugin y un LÉEME; descomprimir en la raíz de la memstick
  <NOMBRE>/INFORME.txt      qué se ha hecho, avisos y comprobaciones

Uso:  venv-ai\\Scripts\\python.exe importar.py "<carpeta>" [--nombre ZALGO] [--lab] [--sin-preview] [--forzar]
"""
import os, sys, re, json, shutil, struct, argparse, subprocess, tempfile, unicodedata, zipfile, wave, time
from concurrent.futures import ThreadPoolExecutor


def limitar_cpu():
    """RBU_CPU = 25/50/75 (opción «Uso del procesador» de la pantalla de inicio): solo esos hilos del procesador y
    prioridad baja. Lo heredan los subprocesos. Tiene que ir ANTES de importar numpy/torch. -> (hilos, total) o None."""
    try:
        pc = int(os.environ.get("RBU_CPU", "100"))
    except ValueError:
        return None
    if not 10 <= pc < 100 or os.name != "nt": return None
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k.GetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    h = k.GetCurrentProcess(); k.SetPriorityClass(h, 0x4000)                       # por debajo de lo normal
    a, b = ctypes.c_size_t(), ctypes.c_size_t()
    if not k.GetProcessAffinityMask(h, ctypes.byref(a), ctypes.byref(b)): return None
    L = [i for i in range(64) if b.value >> i & 1]                                 # los del equipo
    n = max(1, len(L) * pc // 100)
    L2 = (L[::2] + L[1::2])[:n]                                                    # repartidos: antes los núcleos de verdad
    if not k.SetProcessAffinityMask(h, sum(1 << i for i in L2)): return None
    for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "RBU_HILOS"): os.environ[v] = str(n)
    return n, len(L)


CPU_LIMITE = limitar_cpu()

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                                   # customs/
# carpeta de trabajo de cada canción (Z<NOMBRE>), donde el editor las busca: «Proyectos» en el paquete portátil,
# junto a los .bat en el PC de desarrollo
# Paquete portátil (2026-11-25, nombres del usuario): RELEASES = zips de canciones, MAIN PLUGIN = plugin + LÉEME,
# tools/proyectos = trabajo del editor. En el PC de desarrollo: todo en «PARA LA DECK» y las carpetas Z junto a los .bat.
PORTATIL = os.path.isdir(os.path.join(ROOT, "RELEASES"))
CANCIONES = os.path.join(HERE, "proyectos") if PORTATIL else ROOT
# Python: el venv del PC de desarrollo o, en el paquete portátil, el mismo que ejecuta esto (tools/python)
VPY = os.path.join(HERE, "venv-ai", "Scripts", "python.exe")
if not os.path.exists(VPY): VPY = sys.executable
# Demucs: en el paquete portátil sus pesos van en tools/hf (sin internet); los subprocesos heredan esto
if os.path.isdir(os.path.join(HERE, "hf")):
    os.environ.setdefault("HF_HOME", os.path.join(HERE, "hf")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
ATRACDENC = os.path.join(HERE, "atracdenc", "bin", "x86", "atracdenc.exe")
# ffmpeg: el que vaya junto a la herramienta (tools/ffmpeg/ffmpeg.exe, para el paquete portátil), el del PATH o C:\ffmpeg
FFMPEG = next((f for f in (os.path.join(HERE, "ffmpeg", "ffmpeg.exe"), shutil.which("ffmpeg"),
                           os.path.join("C:" + os.sep, "ffmpeg", "bin", "ffmpeg.exe")) if f and os.path.exists(f)), "ffmpeg")
TEMPLATE = os.path.join(HERE, "plantilla", "BEATMATCH.STR.EDAT")   # se rellena sola con buscar_plantilla()
DLC_REL = os.path.join("PSP", "GAME", "ULES01243", "MUSIC", "CONSTANTMOTION", "BEATMATCH.STR.EDAT")


def carpetas_documentos():
    """Todas las carpetas «Documentos» posibles de este usuario. La de verdad se pide a Windows (SHGetKnownFolderPath),
    porque en muchos PCs está dentro de OneDrive (C:\\Users\\X\\OneDrive\\Documentos) y no en ~\\Documents."""
    out = []
    if os.name == "nt":
        try:
            import ctypes, uuid
            from ctypes import wintypes
            guid = uuid.UUID("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}")          # FOLDERID_Documents
            buf = (ctypes.c_byte * 16).from_buffer_copy(guid.bytes_le)
            p = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(buf), 0, None, ctypes.byref(p)) == 0:
                out.append(p.value); ctypes.windll.ole32.CoTaskMemFree(p)
        except Exception:
            pass
    home = os.path.expanduser("~")
    onedrives = [os.environ.get(k) for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")]
    onedrives += [os.path.join(home, "OneDrive")]
    for base in [home] + [o for o in onedrives if o]:
        for n in ("Documents", "Documentos"):
            out.append(os.path.join(base, n))
    vistos, res = set(), []
    for d in out:
        k = os.path.normcase(os.path.abspath(d))
        if k not in vistos and os.path.isdir(d):
            vistos.add(k); res.append(d)
    return res


def memsticks_ppsspp():
    """Carpetas memstick de PPSSPP probables: Documentos\\PPSSPP (con OneDrive incluido), ~\\PPSSPP y la que diga el
    installed.txt de un PPSSPP instalado (ahí guarda PPSSPP la memstick que eligió el usuario)."""
    out = [os.path.join(d, "PPSSPP") for d in carpetas_documentos()] + [os.path.join(os.path.expanduser("~"), "PPSSPP")]
    for pf in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
        if not pf: continue
        for sub in ("PPSSPP", os.path.join("Programs", "PPSSPP")):
            t = os.path.join(pf, sub, "installed.txt")
            try:
                linea = open(t, encoding="utf-8-sig").readline().strip()
                if linea: out.append(linea)
            except OSError:
                pass
            out.append(os.path.join(pf, sub, "memstick"))
    return out


RUTA_MAX_DENTRO = 175    # la ruta más larga dentro de la carpeta (licencias de torch, ~160) + margen para el paquete de GPU


def rutas_largas_ok():
    """True si Windows deja usar rutas de más de 260 caracteres (LongPathsEnabled = 1)."""
    if os.name != "nt": return True
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as k:
            return winreg.QueryValueEx(k, "LongPathsEnabled")[0] == 1
    except OSError:
        return False


def aviso_ruta_larga(base=None):
    """Texto de aviso si la carpeta de la herramienta está tan dentro que sus ficheros pasarían de 260 caracteres
    (Windows falla al leerlos o descargarlos), o None si no hay problema."""
    base = os.path.abspath(base or ROOT)
    if len(base) + RUTA_MAX_DENTRO < 255 or rutas_largas_ok():
        return None
    return (f"AVISO: esta carpeta está en una ruta muy larga ({len(base)} letras):\n  {base}\n"
            "Windows no puede usar ficheros con rutas de más de 260 letras y algunas partes del programa fallarían.\n"
            "Mueve la carpeta a un sitio más corto, por ejemplo  C:\\RBU  o la raíz del USB (D:\\), y vuelve a abrirla.")


def ruta_arrastrada():
    """La ruta que se arrastró encima del .bat, leída de la línea de órdenes ORIGINAL (RBU_CMDLINE = %cmdcmdline%).
    Hace falta porque el Explorador no pone comillas a una ruta sin espacios, y entonces cmd corta en «&» (y se come
    «^»): «Rock&Roll.mp3» llegaba como «Rock». -> ruta, o None."""
    linea, bat = os.environ.get("RBU_CMDLINE", ""), os.environ.get("RBU_BAT", "")
    if not linea or not bat: return None
    i = linea.lower().find(bat.lower())
    if i < 0: return None
    resto = linea[i + len(bat):]
    if resto.startswith('"'): resto = resto[1:]
    resto = resto.strip()
    if resto.endswith('"') and resto.count('"') % 2 == 1: resto = resto[:-1].rstrip()   # comilla final de cmd /c "…"
    if not resto: return None
    if resto.startswith('"'):
        j = resto.find('"', 1)
        r = resto[1:j] if j > 0 else resto[1:]
    else:
        r = resto.split(" ")[0]
    return r if os.path.exists(r) else None


def buscar_plantilla():
    """La plantilla de partitura sale del DLC Constant Motion del propio usuario (no se reparte con la herramienta).
    Busca en: tools/plantilla, el DLC de este proyecto, la memstick de PPSSPP (Documentos, también dentro de OneDrive, o
    la que diga PPSSPP) y cualquier PPSSPP que haya junto a la herramienta. La primera vez la copia a tools/plantilla.
    -> ruta, o None."""
    if os.path.exists(TEMPLATE):
        return TEMPLATE
    cand = [os.path.join(ROOT, "..", "ULES01243", "MUSIC", "CONSTANTMOTION", "BEATMATCH.STR.EDAT")]
    cand += [os.path.join(m, DLC_REL) for m in memsticks_ppsspp()]
    for base in (ROOT, os.path.dirname(ROOT)):            # PPSSPP portátil junto a la herramienta
        try:
            for d in os.listdir(base):
                for sub in ("memstick", ""):
                    cand.append(os.path.join(base, d, sub, DLC_REL))
        except OSError:
            pass
    for c in cand:
        if os.path.isfile(c):
            try:
                import estrellas
                estrellas.localizar(open(c, "rb").read())
            except Exception:
                continue
            os.makedirs(os.path.dirname(TEMPLATE), exist_ok=True)
            shutil.copy(c, TEMPLATE)
            return TEMPLATE
    return None


FALTA_PLANTILLA = """ERROR: no encuentro la plantilla de partitura del DLC «Constant Motion» (Dream Theater).
Hace falta tener ese DLC. Cópialo una sola vez así:
  1. En la memstick de PPSSPP, abre  PSP\\GAME\\ULES01243\\MUSIC\\CONSTANTMOTION
  2. Copia el fichero  BEATMATCH.STR.EDAT  a la carpeta  {dst}
  3. Vuelve a arrastrar la canción.
(La memstick suele estar en Documentos\\PPSSPP, o en OneDrive\\Documentos\\PPSSPP; para saberlo seguro, en PPSSPP:
Ajustes > Sistema > Carpeta de la memstick.)"""
LAB_MUSIC = os.path.join(ROOT, "lab", "ppsspp", "memstick", "PSP", "GAME", "ULES01243", "MUSIC")
SR = 44100
ORDER = ["drums", "bass", "guitar", "vocals", "fill"]          # orden de pistas del .ATM
INSTR = ["drums", "bass", "guitar", "vocals"]                  # orden de pistas del .rbu
NOMBRE_ES = {"drums": "batería", "bass": "bajo", "guitar": "guitarra", "vocals": "voz", "fill": "resto"}
DIF_ES = ["Fácil", "Medio", "Difícil", "Experto"]
MAX_DENS = {"drums": 13, "bass": 12, "guitar": 12, "vocals": 6}   # máx. notas en 1 s en Wake Up Dead (Experto)
AUDIO_EXT = (".ogg", ".opus", ".mp3", ".wav", ".flac", ".m4a")
TAIL_GAP = 120


class Informe:
    def __init__(self):
        self.lineas, self.avisos, self.errores = [], [], []

    def paso(self, t):
        print(f"\n== {t}", flush=True); self.lineas.append(f"\n## {t}")

    def info(self, t):
        print("   " + t, flush=True); self.lineas.append("- " + t)

    def aviso(self, t):
        print("   AVISO: " + t, flush=True); self.avisos.append(t); self.lineas.append("- ⚠ " + t)

    def error(self, t):
        print("   ERROR: " + t, flush=True); self.errores.append(t); self.lineas.append("- ✖ " + t)


def run(args, log=None, **kw):
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        raise SystemExit(f"Falló: {' '.join(map(str, args))}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r.stdout


def parse_ini(path):
    d = {}
    if os.path.exists(path):
        for l in open(path, encoding="utf-8-sig", errors="replace"):
            k, sep, v = l.partition("=")
            if sep:
                d[k.strip().lower()] = v.strip()
    return d


def nombre_auto(titulo):
    s = unicodedata.normalize("NFKD", titulo).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"^(THE|A|AN|EL|LA|LOS|LAS)\s+", "", s)
    s = re.sub(r"[^A-Z0-9]", "", s)
    return ("Z" + s)[:19] if s else "ZCUSTOM"


# ------------------------------------------------------------------------------------------------ audio
def buscar_audio(src):
    """-> {clave: [rutas]} con clave drums/bass/rhythm/guitar/vocals/keys/song/crowd."""
    found = {}
    for f in sorted(os.listdir(src)):
        base, ext = os.path.splitext(f.lower())
        if ext not in AUDIO_EXT or base.startswith("preview"):
            continue
        k = re.sub(r"[_\s-]*\d+$", "", base)                    # drums_1 -> drums, vocals_2 -> vocals
        k = {"drum": "drums", "vocal": "vocals", "voice": "vocals", "backing": "song", "music": "song",
             "rhythm guitar": "rhythm", "guitar1": "guitar", "lead": "guitar"}.get(k, k)
        found.setdefault(k, []).append(os.path.join(src, f))
    return found


def leer(path, tmpdir):
    """Cualquier audio -> float64 (n, 2) a 44100 Hz (ffmpeg)."""
    os.makedirs(tmpdir, exist_ok=True)
    # mp3/ogg/opus/flac/wav los lee soundfile sin ffmpeg (comprobado con Master of Puppets y ROSE: mismas muestras,
    # desfase 0); ffmpeg solo para lo demás (m4a, aac…), así el paquete portátil no lo necesita.
    try:                       # libmpg123 escribe avisos inofensivos de etiquetas ID3 en stderr («error: No comment
        sys.stderr.flush()     # text…»): se silencian para no asustar
        guarda = os.dup(2); nulo = os.open(os.devnull, os.O_WRONLY); os.dup2(nulo, 2)
        try:
            x, sr = sf.read(path, always_2d=True, dtype="float64")
        finally:
            os.dup2(guarda, 2); os.close(guarda); os.close(nulo)
    except Exception:
        x = None
    if x is not None and len(x):
        if x.shape[1] == 1: x = np.repeat(x, 2, 1)
        elif x.shape[1] > 2: x = x[:, :2]
        if sr != SR:
            from math import gcd
            from scipy.signal import resample_poly
            g = gcd(SR, sr); x = resample_poly(x, SR // g, sr // g, axis=0)
        return x
    if FFMPEG == "ffmpeg" and not shutil.which("ffmpeg"):
        raise SystemExit(f"ERROR: no sé leer «{os.path.basename(path)}». Conviértelo a mp3, ogg, flac o wav "
                         "(o pon ffmpeg.exe en tools\\ffmpeg).")
    out = os.path.join(tmpdir, os.path.basename(path) + ".wav")
    if not os.path.exists(out):
        run([FFMPEG, "-v", "error", "-y", "-i", path, "-ar", str(SR), "-ac", "2", out])
    x, sr = sf.read(out, always_2d=True)
    return x


LEAD_IN_S = 2.0     # audio suelto: silencio al principio, para que dé tiempo a ver las primeras notas


# coletillas de vídeos y descargas que no son parte del título (entre paréntesis/corchetes o sueltas al final)
_COLETILLA = (r"official(?:\s+music)?\s+(?:video|audio|visuali[sz]er|lyric\s+video)|music\s+video|lyric\s+video|"
              r"visuali[sz]er|official\s+audio|audio\s+oficial|v[ií]deo\s+oficial|"
              r"hd|hq|4k|1080p|720p|remaster(?:ed)?(?:\s+\d{4})?|\d{4}\s+remaster(?:ed)?|"
              r"free\s+download|out\s+now|with\s+lyrics")
# solo entre paréntesis/corchetes (sueltas al final podrían ser parte del título: «Yellow Submarine», «Audio»)
_COLETILLA_PAR = _COLETILLA + r"|videoclip(?:\s+oficial)?|lyrics?|letra\b.*|sub(?:s|titulad[oa]s?)\b.*|audio|video|v[ií]deo|explicit|clean"


def limpiar_nombre(t):
    """Quita coletillas de YouTube/descargas: «(Official Video)», «[HD]», «Visualiser», «- Remastered 2011»…"""
    t = re.sub(r"[_]+", " ", t)
    t = re.sub(r"\s*[\(\[\{][^\)\]\}]*?\b(?:" + _COLETILLA_PAR + r")\b[^\)\]\}]*[\)\]\}]", "", t, flags=re.I)
    for _ in range(3):
        t = re.sub(r"(?:\s+[-–—|/]+)?\s+(?:" + _COLETILLA + r")\s*$", "", t, flags=re.I)
    t = re.sub(r"\s+(?:ft\.?|feat\.?)\s+.*$", "", t, flags=re.I) if len(t) > 40 else t
    t = re.sub(r"\s*(?://|\|).*$", "", t)               # «ROSE // ANNA TSUCHIYA [ LETRA…]» -> lo anterior
    return re.sub(r"\s{2,}", " ", t).strip(" -–—_.")


def _etiquetas(path):
    """(título, artista) de las etiquetas internas del audio (ID3, Vorbis…) o ('', '')."""
    try:
        sys.stderr.flush(); guarda = os.dup(2); nulo = os.open(os.devnull, os.O_WRONLY); os.dup2(nulo, 2)
        try:
            with sf.SoundFile(path) as s:
                return (s.title or "").strip(), (s.artist or "").strip()
        finally:
            os.dup2(guarda, 2); os.close(guarda); os.close(nulo)
    except Exception:
        return "", ""


def _igual(a, b):
    norm = lambda x: re.sub(r"[^0-9a-zà-ÿ]+", "", unicodedata.normalize("NFC", x.lower()))
    a, b = norm(a), norm(b)
    return bool(a) and bool(b) and (a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)))


def titulo_artista_de_fichero(path):
    """Nombre del fichero -> (título, artista). «Artista - Título» por defecto (desde 2026-12-20: es como viene casi todo,
    «Ellie Goulding - By The End Of The Night (Visualiser)»); si las etiquetas dicen que está al revés (el ARTISTA
    coincide con la parte de la derecha, o el TÍTULO con la de la izquierda), «Título - Artista». Las etiquetas solas no bastan: en vídeos descargados el
    «artista» suele ser quien lo subió. Sin «-» en el nombre: las etiquetas si las hay.
    Mayúsculas iniciales si venía todo en mayúsculas. Se puede cambiar en el editor."""
    base = limpiar_nombre(os.path.splitext(os.path.basename(path))[0])
    et_tit, et_art = (limpiar_nombre(x) for x in _etiquetas(path))
    fix = lambda t: t.title() if t.isupper() else t
    partes = [p.strip() for p in re.split(r"\s+[-–—]\s+", base, maxsplit=1) if p.strip()]
    if len(partes) == 2:
        a, b = partes
        if et_art and _igual(et_art, a) != _igual(et_art, b):      # el artista de las etiquetas es uno de los dos
            return (fix(b), fix(a)) if _igual(et_art, a) else (fix(a), fix(b))
        solo_tit = et_tit if " - " not in et_tit else ""     # «Artista - Título» en la etiqueta no sirve aquí
        if solo_tit and _igual(solo_tit, a) and not _igual(solo_tit, b):
            return fix(a), fix(b)
        return fix(b), fix(a)
    if et_tit and " - " not in et_tit:
        return fix(et_tit), fix(et_art) if et_art else "Desconocido"
    if et_tit:                                              # etiqueta de título «Artista - Título»
        return titulo_artista_de_fichero_txt(et_tit, et_art, fix)
    return fix(partes[0] if partes else base), "Desconocido"


def titulo_artista_de_fichero_txt(txt, et_art, fix):
    a, _, b = (p.strip() for p in txt.partition(" - "))
    return (fix(a), fix(b)) if et_art and _igual(et_art, b) and not _igual(et_art, a) else (fix(b), fix(a))


def preparar_audio_suelto(src, work, inf):
    """Un audio con la canción entera -> Demucs (6 pistas) -> nuestras 5, con LEAD_IN_S de silencio delante."""
    tmp = os.path.join(work, "dec")
    m = leer(src, tmp)
    pre = np.zeros((int(LEAD_IN_S * SR), 2))
    m = np.concatenate([pre, m])
    inf.info(f"audio: {os.path.basename(src)} ({(len(m) / SR) - LEAD_IN_S:.1f} s) + {LEAD_IN_S:g} s de silencio al principio")
    base = os.path.join(work, "mezcla_para_demucs.wav")
    if not os.path.exists(base):
        sf.write(base, m, SR, subtype="PCM_16")
    dm = demucs(base, os.path.join(work, "stems"), inf)
    cero = 0 * dm["drums"]
    pistas = {k: dm[k] for k in INSTR}
    pistas["fill"] = dm.get("other", cero) + dm.get("piano", cero)
    inf.info("pistas: batería, bajo, guitarra y voz separadas con " + ("RoFormer; «resto» = mezcla menos esas 4"
             if SEPARADOR == "roformer" else "Demucs; «resto» = otros + piano"))
    return pistas, m, {"song": [src]}, True


def partitura_transcrita(pistas, mezcla, ini, src, pj_path, rbu_path, inf, bpm_aprox=None):
    import transcribir, proyecto as P
    t0 = time.time()
    entrada = {k: pistas[k] for k in INSTR}
    entrada["mix"] = mezcla
    import transcriptor as T, sencillez as SZ
    T.EXIGENCIA = EXIGENCIA                     # (hasta 2026-11-29 la exigencia no llegaba aquí: solo a las pistas que faltaban)
    pj = transcribir.transcribir(entrada, SR, ini["name"], ini["artist"], informe=inf.info,
                                 bpm_aprox=bpm_aprox, detalle={k: SZ.factor(v) for k, v in SENCILLEZ.items()})
    pj["origen"] = os.path.abspath(src)
    pj["exigencia"] = EXIGENCIA
    aplicar_sencillez(pj, pistas, INSTR, inf)
    data, avisos, end_ms = P.compilar(json.loads(json.dumps(pj)))
    for x in avisos:
        inf.info("AVISO " + str(x))
    open(rbu_path, "wb").write(data)
    json.dump(pj, open(pj_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    inf.info(f"partitura transcrita en {time.time() - t0:.0f} s; final {end_ms / 1000:.1f} s")
    return end_ms / 1000


def aplicar_sencillez(pj, pistas, insts, inf):
    """Barra «Más sencilla ↔ Más completa» de cada instrumento (--dificultad), en las pistas que crea el modelo."""
    import sencillez as SZ
    pj["sencillez"] = dict(SENCILLEZ)
    for k in insts:
        v = SENCILLEZ.get(k, 0)
        if v: inf.info(f"{k}: {SZ.nombre(v)}")
        r = SZ.aplicar(pj, k, v, pistas[k], SR)
        if r: inf.info(f"{k} más sencilla: Fácil/Medio/Difícil/Experto " + "/".join(f"{a}->{b}" for a, b in r) + " notas")


def suma(lista):
    n = max(len(x) for x in lista)
    y = np.zeros((n, 2))
    for x in lista:
        y[:len(x)] += x
    return y


SEPARADOR = "roformer"   # por defecto BS-Roformer-SW (más preciso en guitarra/bajo/voz: comparar_separadores.py, 12 oficiales
                         # reservadas, 2026-11-25; confirmado en campo 2026-11-26). «demucs» (htdemucs_6s) = rápido, ~2 min
SENCILLEZ = {}           # --dificultad guitar=-3,bass=0,...: barra «Más sencilla ↔ Más completa» por instrumento (sencillez.py)
EXIGENCIA = 1.0          # --exigencia: 1 = equilibrio; más = menos notas dudosas; menos = entran más (0,5 a 1,5)
ROFORMER = "BS-Roformer-SW.ckpt"
PESOS_SEP = os.path.join(HERE, "modelos_sep")
USAR_GPU = True          # --cpu lo desactiva

# GPU en cualquier PC (gpu_pack.py): se detecta la tarjeta (NVIDIA / AMD Radeon / Intel Arc), se descarga UNA vez el torch
# de GPU de la misma versión en tools\gpu\<paquete> y separar_roformer.py lo pone delante del torch de CPU.
# En el PC de desarrollo queda además el Python de ComfyUI-ROCm (M:\Zluda + tools\gpu-libs) como reserva.
# Se usa SOLO si pasa la comprobación: separar 20 s de prueba en GPU y CPU, pistas prácticamente iguales y la GPU más
# rápida. Sin GPU útil, si no pasa la prueba o si falla a mitad: CPU y un AVISO.
GPU_PY_ZLUDA = os.environ.get("RBU_GPU_PYTHON") or r"M:\Zluda\python_env\python.exe"
GPU_LIBS = os.path.join(HERE, "gpu-libs")
GPU_OK = os.path.join(HERE, "gpu_comprobada.json")
GPU_SDR_MIN = 25.0       # dB entre la pista de GPU y la de CPU en la prueba (RX 6700 XT: 33 dB; las 12 reservadas dan notas idénticas)
GPU_RAPIDEZ = 0.7        # la GPU tiene que tardar como mucho el 70 % que la CPU (si no, no compensa: integradas flojas)
AVISO_CPU = "la separación va por la CPU: tardará ~20-30 min por canción (con una GPU compatible, ~2 min)"
GPU = None               # (python, entorno extra, descripción) elegido por gpu_lista


def _separar_sub(py, mezcla, out, disp, env=None):
    os.makedirs(out, exist_ok=True)
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([py, os.path.join(HERE, "separar_roformer.py"), mezcla, out, disp, PESOS_SEP, ROFORMER],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=e)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"ok": False, "error": (r.stderr or r.stdout)[-600:]}


def _pistas_sanas(d):
    for k in INSTR:
        f = os.path.join(d, k + ".wav")
        if not os.path.exists(f):
            return False
        y, _ = sf.read(f, always_2d=True)
        if len(y) == 0 or not np.isfinite(y).all():
            return False
    return True


def _candidato_gpu(inf):
    """-> (python, entorno, descripción) o None. Detecta la tarjeta y, si hace falta, descarga su paquete."""
    import gpu_pack as GP
    pk, expl = GP.elegir()
    if pk:
        if not GP.instalado(pk):
            inf.info(f"tarjeta gráfica: {expl}")
            ok, err = GP.instalar(pk, VPY, inf.info)
            if not ok:
                inf.aviso(f"no se pudo descargar el paquete de la tarjeta ({' '.join(err)[:200]})"
                         + ("" if "ruta demasiado larga" in " ".join(err) else "; ¿sin internet?"))
        if GP.instalado(pk):
            return VPY, {"RBU_GPU_PACK": GP.ruta(pk)}, expl
    if os.path.exists(GPU_PY_ZLUDA) and os.path.isdir(GPU_LIBS):
        return GPU_PY_ZLUDA, {}, "ComfyUI-ROCm (M:\\Zluda)"
    if not pk:
        inf.aviso(f"sin aceleración por tarjeta gráfica ({expl}); " + AVISO_CPU)
    return None


def gpu_lista(inf):
    """True si hay una GPU comprobada en este equipo (la prueba se hace una vez y se guarda en gpu_comprobada.json)."""
    global GPU
    if not USAR_GPU:
        inf.info("--cpu: " + AVISO_CPU)
        return False
    cand = _candidato_gpu(inf)
    if not cand:
        return False
    py, env, expl = cand
    try:
        e = dict(os.environ); e.update(env)
        r = subprocess.run([py, "-c", "import os,sys,json\np=os.environ.get('RBU_GPU_PACK')\nif p: sys.path.insert(0,p)\n"
                            "import torch\nx=hasattr(torch,'xpu') and torch.xpu.is_available()\n"
                            "n=torch.cuda.get_device_name(0) if torch.cuda.is_available() else (torch.xpu.get_device_name(0) if x else '')\n"
                            "print(json.dumps({'gpu': n, 'torch': torch.__version__}))"],
                           capture_output=True, text=True, timeout=300, env=e)
        info = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        info = {"gpu": ""}
    if not info.get("gpu"):
        inf.aviso(f"torch no llega a usar la tarjeta ({expl}); " + AVISO_CPU)
        return False
    clave = f"{info['gpu']} | torch {info['torch']}"
    hecho = json.load(open(GPU_OK, encoding="utf-8")) if os.path.exists(GPU_OK) else {}
    if clave in hecho:
        if hecho[clave]["ok"]:
            GPU = (py, env, info["gpu"])
            return True
        inf.aviso(f"la tarjeta ({info['gpu']}) no pasó la comprobación ({hecho[clave].get('motivo')}); " + AVISO_CPU)
        return False
    # prueba única: 20 s de señal de prueba separados en GPU y en CPU; las 4 pistas deben coincidir y la GPU ir más rápida
    inf.info(f"primera vez con esta tarjeta ({info['gpu']}): compruebo que separa igual que la CPU (~3 min)…")
    tmp = tempfile.mkdtemp(prefix="rbu_gpu_")
    try:
        rng = np.random.default_rng(7)
        n = 20 * 44100
        t = np.arange(n) / 44100
        x = 0.25 * np.sin(2 * np.pi * 110 * t) * (np.sin(2 * np.pi * 2 * t) > 0)
        x = x + 0.2 * np.sin(2 * np.pi * 440 * t) * (np.mod(t, 1.0) < 0.6)
        x = x + 0.3 * rng.standard_normal(n) * (np.mod(t, 0.5) < 0.03)
        x = np.clip(x, -0.9, 0.9)
        m = os.path.join(tmp, "prueba.wav")
        sf.write(m, np.stack([x, x], 1), 44100, subtype="PCM_16")
        _separar_sub(py, m, os.path.join(tmp, "calienta"), "gpu", env)      # la 1.ª vez compila/carga: no cuenta
        g = _separar_sub(py, m, os.path.join(tmp, "gpu"), "gpu", env)
        c = _separar_sub(VPY, m, os.path.join(tmp, "cpu"), "cpu")
        motivo, peor = None, None
        if not g.get("ok"):
            motivo = "error en la tarjeta: " + str(g.get("error"))[:200]
        elif not c.get("ok"):
            motivo = "error en la CPU de referencia: " + str(c.get("error"))[:200]
        elif not _pistas_sanas(os.path.join(tmp, "gpu")):
            motivo = "pistas vacías o con valores no válidos"
        else:
            peor = 99.0
            for k in INSTR:
                a, _ = sf.read(os.path.join(tmp, "cpu", k + ".wav"))
                b, _ = sf.read(os.path.join(tmp, "gpu", k + ".wav"))
                nn = min(len(a), len(b))
                a, b = a[:nn], b[:nn]
                if (a ** 2).sum() < 1e-6:
                    continue
                peor = min(peor, float(10 * np.log10((a ** 2).sum() / max(1e-12, ((a - b) ** 2).sum()))))
            if peor < GPU_SDR_MIN:
                motivo = f"las pistas no salen iguales que en la CPU ({peor:.1f} dB)"
            elif g["s"] > GPU_RAPIDEZ * c["s"]:
                motivo = f"no es más rápida que el procesador ({g['s']:.0f} s frente a {c['s']:.0f} s)"
        ok = motivo is None
        hecho[clave] = {"ok": ok, "motivo": motivo, "parecido_db": peor, "fecha": time.strftime("%Y-%m-%d %H:%M"),
                        "s_gpu": g.get("s"), "s_cpu": c.get("s"), "via": expl}
        json.dump(hecho, open(GPU_OK, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if ok:
            GPU = (py, env, info["gpu"])
            inf.info(f"tarjeta comprobada: separa igual que la CPU ({peor:.0f} dB de parecido; prueba {g.get('s')} s "
                     f"frente a {c.get('s')} s)")
        else:
            inf.aviso(f"la tarjeta ({info['gpu']}) no pasó la comprobación ({motivo}); " + AVISO_CPU)
        return ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def roformer(mezcla_path, outdir, inf):
    sep = os.path.join(outdir, "bs_roformer_sw")
    if not os.path.exists(os.path.join(sep, "drums.wav")):
        if not os.path.exists(os.path.join(PESOS_SEP, ROFORMER)):
            inf.info("primera vez: descargando el modelo RoFormer (~700 MB, hace falta internet)…")
        hecho = False
        if gpu_lista(inf):
            inf.info("separando instrumentos con RoFormer (BS-Roformer-SW) en la GPU: ~2 min por canción…")
            g = _separar_sub(GPU[0], mezcla_path, sep, "gpu", GPU[1])
            if g.get("ok") and _pistas_sanas(sep):
                inf.info(f"separación hecha en {g['s']:.0f} s ({g['dispositivo']})")
                hecho = True
            else:
                inf.aviso("la GPU falló a mitad (" + str(g.get("error", "pistas no válidas"))[:200] + "); " + AVISO_CPU)
                shutil.rmtree(sep, ignore_errors=True)
        if not hecho:
            inf.info("separando instrumentos con RoFormer (BS-Roformer-SW) en la CPU: ~20-30 min por canción; ten paciencia…")
            t0 = time.time()
            tmp = os.path.join(outdir, "bs_roformer_tmp")
            os.makedirs(tmp, exist_ok=True)
            from audio_separator.separator import Separator
            # SIN FFMPEG, también en la CPU (2026-11-28, amigo con GTX 970): audio-separator lo exige al arrancar y lo
            # usa para escribir; la mezcla es un .wav y con use_soundfile=True escribe con soundfile (como separar_roformer)
            if not shutil.which("ffmpeg"):
                Separator.check_ffmpeg_installed = lambda self: None
            s = Separator(model_file_dir=PESOS_SEP, output_dir=tmp, log_level=30, use_soundfile=True)
            s.load_model(model_filename=ROFORMER)
            hechos = s.separate(mezcla_path)
            os.makedirs(sep, exist_ok=True)
            for f in hechos:
                f = f if os.path.isabs(f) else os.path.join(tmp, f)
                m = re.search(r"_\(([A-Za-z]+)\)_", os.path.basename(f))
                if m:
                    os.replace(f, os.path.join(sep, m.group(1).lower() + ".wav"))
            shutil.rmtree(tmp, ignore_errors=True)
            inf.info(f"separación hecha en {time.time() - t0:.0f} s (CPU)")
    out = {}
    for k in ("drums", "bass", "guitar", "vocals", "other", "piano"):
        f = os.path.join(sep, k + ".wav")
        if os.path.exists(f):
            y, sr = sf.read(f, always_2d=True)
            if sr != SR:
                from scipy.signal import resample_poly
                from math import gcd
                g = gcd(sr, SR); y = resample_poly(y, SR // g, sr // g, axis=0)
            out[k] = y
    if not all(k in out for k in INSTR):
        raise SystemExit("ERROR: la separación con RoFormer no ha sacado las 4 pistas (batería, bajo, guitarra, voz)")
    # BS-Roformer-SW deja «other»/«piano» casi vacías (medido: ~0) y lo que no asigna se pierde: el «resto» del juego
    # es la mezcla MENOS las 4 pistas (teclados, sintes… y lo que el modelo no sepa dónde poner)
    m, sr = sf.read(mezcla_path, always_2d=True)
    n = min(len(m), *(len(out[k]) for k in INSTR))
    piano = out["piano"][:n] if "piano" in out and len(out["piano"]) >= n else None
    out = {k: out[k][:n] for k in INSTR}
    out["other"] = m[:n] - sum(out[k] for k in INSTR)
    if piano is not None:          # aparte (rb3con: el teclado puede ser la «guitarra»); el resto = other + piano, igual que antes
        out["piano"] = piano; out["other"] = out["other"] - piano
    return out


def demucs(mezcla_path, outdir, inf):
    if SEPARADOR == "roformer":
        return roformer(mezcla_path, outdir, inf)
    sep = os.path.join(outdir, "htdemucs_6s", os.path.splitext(os.path.basename(mezcla_path))[0])
    if not os.path.exists(os.path.join(sep, "drums.wav")):
        inf.info("separando instrumentos con Demucs (htdemucs_6s, CPU: ~2 min por canción)…")
        t0 = time.time()
        run([VPY, "-m", "demucs", "-n", "htdemucs_6s", "-o", outdir, mezcla_path])
        inf.info(f"separación hecha en {time.time() - t0:.0f} s")
    return {k: sf.read(os.path.join(sep, k + ".wav"), always_2d=True)[0]
            for k in ("drums", "bass", "guitar", "vocals", "other", "piano")
            if os.path.exists(os.path.join(sep, k + ".wav"))}


def preparar_audio(src, work, inf, forzar_demucs):
    """-> dict pista -> estéreo (n,2); además la mezcla completa estéreo (para la vista previa)."""
    found = buscar_audio(src)
    tmp = os.path.join(work, "dec")
    inf.info("ficheros de audio: " + ", ".join(f"{k}×{len(v)}" for k, v in found.items()) if found else "ninguno")
    if not found:
        raise SystemExit("ERROR: la carpeta no tiene audio (song.ogg, guitar.ogg…)")
    S = {k: suma([leer(p, tmp) for p in v]) for k, v in found.items() if k != "crowd"}
    if "crowd" in found:
        inf.info("crowd (público) ignorado")
    pistas = {}
    usado = set()
    if "drums" in S: pistas["drums"] = S["drums"]; usado.add("drums")
    if "bass" in S:
        pistas["bass"] = S["bass"]; usado.add("bass")
    elif "rhythm" in S:                                  # en Rock Band / Clone Hero rhythm.ogg suele ser el bajo
        pistas["bass"] = S["rhythm"]; usado.add("rhythm")
        inf.info("rhythm.* usado como BAJO (convención de Rock Band)")
    if "guitar" in S: pistas["guitar"] = S["guitar"]; usado.add("guitar")
    if "vocals" in S: pistas["vocals"] = S["vocals"]; usado.add("vocals")
    resto = [S[k] for k in S if k not in usado]          # song (acompañamiento), keys, rhythm si sobra…
    faltan = [k for k in INSTR if k not in pistas]
    separadas = False
    if (faltan or forzar_demucs) and "song" in S:
        base = os.path.join(work, "mezcla_para_demucs.wav")
        if not os.path.exists(base):
            sf.write(base, S["song"], SR, subtype="PCM_16")
        dm = demucs(base, os.path.join(work, "stems"), inf)
        separadas = True
        for k in (INSTR if forzar_demucs else faltan):
            pistas[k] = dm[k]
            inf.info(f"{NOMBRE_ES[k]}: sacada de la mezcla con el separador")
        # el acompañamiento ya no es «song» entero: lo que Demucs no asignó a nuestras pistas
        resto = [S[k] for k in S if k not in usado and k != "song"]
        sobra = dm.get("other", 0 * dm["drums"]) + dm.get("piano", 0 * dm["drums"])
        # rb3con con el TECLADO como guitarra: la pista de guitarra del juego es la de piano del separador, y su guitarra
        # pasa al acompañamiento (sigue sonando). Si el piano sale casi vacío (sintes que no reconoce), se queda la guitarra.
        if "guitar" in (INSTR if forzar_demucs else faltan) and "piano" in dm \
                and os.path.exists(os.path.join(src, "teclado_como_guitarra.txt")):
            e_p, e_g = float(np.mean(dm["piano"] ** 2)), float(np.mean(dm["guitar"] ** 2))
            if e_p >= 0.3 * e_g:
                pistas["guitar"] = dm["piano"]
                sobra = dm.get("other", 0 * dm["drums"]) + dm["guitar"]
                inf.info("guitarra = pista de PIANO del separador (la partitura de guitarra es la de teclado)")
            else:
                inf.aviso("la partitura de guitarra es la de teclado, pero el separador apenas encuentra piano: se usa "
                          "su pista de guitarra (al fallar notas se silenciará eso)")
        resto.append(sobra)
        # (las partes separadas que ya tienen pista de estudio no se usan: sonarían dobles)
    elif faltan:
        inf.aviso("sin pista de " + ", ".join(NOMBRE_ES[k] for k in faltan) + " ni mezcla para separarla: quedará en silencio")
    for k in faltan:
        pistas.setdefault(k, np.zeros((1, 2)))
    pistas["fill"] = suma(resto) if resto else np.zeros((1, 2))
    mezcla = suma(list(pistas.values()))
    return pistas, mezcla, found, separadas


SONORIDAD = -13.6        # dB de la suma de las 5 pistas en las oficiales (mediana de 20; de -14,8 a -12,5), 2026-12-02
PICO_SUMA = 0.85         # el códec sube los picos (x1,02 a x1,57 medido): dejar margen o la suma satura en el juego («pop»)


def ganancia_juego(mono):
    """<= 1: baja el volumen común para que la SUMA de las pistas suene como las oficiales. Nunca sube."""
    s = np.zeros(max(len(v) for v in mono.values()))
    for v in mono.values(): s[:len(v)] += v
    m = len(s) // 17640; pico = float(np.max(np.abs(s)))
    if m < 1 or pico < 1e-4: return 1.0
    e = np.sqrt((s[:m * 17640].reshape(m, 17640) ** 2).mean(1))      # trozos de 0,4 s, sin contar los silencios
    db = 20 * np.log10(np.sqrt((e[e > e.max() * .1] ** 2).mean()))
    return float(min(1.0, 10 ** ((SONORIDAD - db) / 20), PICO_SUMA / pico))


def escribir_pistas(pistas, wavdir, dur_min_s, inf):
    """5 WAV mono de igual longitud, múltiplo de 1024 muestras, ganancia común si satura. -> segundos."""
    n = max(len(v) for v in pistas.values())
    total = max(n + 4 * SR, int(dur_min_s * SR))
    total = ((total + 1023) // 1024) * 1024
    mono = {k: v.mean(axis=1) for k, v in pistas.items()}
    peak = max(np.max(np.abs(v)) for v in mono.values())
    gain = 0.98 / peak if peak > 0.98 else 1.0
    gain = min(gain, ganancia_juego(mono))
    os.makedirs(wavdir, exist_ok=True)
    for k in ORDER:
        y = np.zeros(total)
        v = mono[k]
        y[:len(v)] = v * gain
        sf.write(os.path.join(wavdir, k + ".wav"), y, SR, subtype="PCM_16")
        rms = float(np.sqrt(np.mean(y ** 2)))
        if rms < 1e-4:
            inf.aviso(f"pista de {NOMBRE_ES[k]} en silencio")
    inf.info(f"5 pistas mono de {total / SR:.2f} s (audio original {n / SR:.2f} s + silencio final)"
             + (f", volumen al {100 * gain:.0f} % (como las oficiales, para no saturar)" if gain < 1 else ""))
    return total / SR


# ------------------------------------------------------------------------------------------------ .rbu
def leer_rbu(path):
    b = open(path, "rb").read()
    off = 244
    def u32():
        nonlocal off
        v = struct.unpack_from("<I", b, off)[0]; off += 4; return v
    title = b[4:52].split(b"\0")[0].decode("utf-8", "replace")
    artist = b[52:100].split(b"\0")[0].decode("utf-8", "replace")
    n = u32(); tempo = [struct.unpack_from("<fiI", b, off + 12 * i) for i in range(n)]; off += 12 * n
    n = u32(); off += 8 * n
    n = u32(); off += 16 * n
    niveles = []
    for lv in range(4):
        ln = u32(); fin = off + ln
        gems = []
        for t in range(4):
            n = u32()
            gems.append([struct.unpack_from("<fIHHHBBI", b, off + 20 * i) for i in range(n)]); off += 20 * n
        bars = []
        for t in range(4):
            n = u32(); bars.append(n); off += 16 * n
        solos = []
        for t in range(4):
            n = u32(); solos.append(n); off += 20 * n
        assert off == fin, f"nivel {lv}: tamaño incoherente"
        niveles.append({"gems": gems, "bars": bars, "solos": solos})
    assert off == len(b), "bytes sobrantes al final del .rbu"
    return {"title": title, "artist": artist, "tempo": tempo, "niveles": niveles}


def comprobar_rbu(rbu, audio_s, inf):
    ok = True
    ultimo_ms = 0.0
    for lv, nv in enumerate(rbu["niveles"]):
        cuentas = []
        for t, name in enumerate(INSTR):
            g = nv["gems"][t]
            cuentas.append(f"{NOMBRE_ES[name]} {len(g)}")
            if len(g) <= 1:
                inf.aviso(f"{DIF_ES[lv]}: {NOMBRE_ES[name]} sin partitura (1 nota de relleno para que la canción termine)")
            if any(x[5] == 0 or x[5] > 15 for x in g):
                inf.error(f"{DIF_ES[lv]} {NOMBRE_ES[name]}: gemas con carriles inválidos"); ok = False
            n3 = sum(1 for x in g if bin(x[5]).count("1") > 2)
            if n3 > max(2, 0.01 * len(g)):      # Harmonix: ~0,4 % de 3 botones y 4 botones casi nunca (clímax)
                inf.aviso(f"{DIF_ES[lv]} {NOMBRE_ES[name]}: {n3} acordes de 3+ botones (las oficiales, ~0,4 %)")
            ticks = [x[1] for x in g]
            if ticks != sorted(ticks) or len(set(ticks)) != len(ticks):
                inf.error(f"{DIF_ES[lv]} {NOMBRE_ES[name]}: gemas desordenadas o repetidas"); ok = False
            pisan = sum(1 for a, c in zip(g, g[1:]) if a[4] > 58 and a[1] + a[4] > c[1] - TAIL_GAP)
            if pisan:
                inf.aviso(f"{DIF_ES[lv]} {NOMBRE_ES[name]}: {pisan} notas largas pisan a la siguiente")
            if nv["solos"][t] > 3:
                inf.error(f"{DIF_ES[lv]} {NOMBRE_ES[name]}: {nv['solos'][t]} solos (el juego admite 3)"); ok = False
            if g:
                ultimo_ms = max(ultimo_ms, g[-1][0] + g[-1][2])
            if lv == 3 and len(g) > 1:
                ms = np.array([x[0] for x in g])
                j = np.searchsorted(ms, ms + 1000.0)
                dens = j - np.arange(len(ms))
                mx = int(dens.max())
                lim = MAX_DENS[name]
                txt = f"Experto {NOMBRE_ES[name]}: máx. {mx} notas en 1 s (oficial ≤ {lim})"
                if mx > lim:
                    zonas = []
                    for i in np.where(dens > lim)[0]:
                        s = ms[i] / 1000
                        if not zonas or s - zonas[-1][1] > 2:
                            zonas.append([s, s])
                        else:
                            zonas[-1][1] = s
                    inf.aviso(txt + " en " + ", ".join(f"{int(a // 60)}:{a % 60:04.1f}" for a, _ in zonas[:8])
                              + (" …" if len(zonas) > 8 else "") + " → candidato a reducir en el editor")
                else:
                    inf.info(txt)
        inf.info(f"{DIF_ES[lv]}: " + ", ".join(cuentas) + f"; solos {sum(nv['solos'])}")
    margen = audio_s - ultimo_ms / 1000
    inf.info(f"última nota termina a {ultimo_ms / 1000:.2f} s; el audio dura {audio_s:.2f} s (margen {margen:.1f} s)")
    if margen < 5:
        inf.error("el audio no deja margen suficiente tras la última nota: la canción se congelaría al final"); ok = False
    return ok


def repartir_manos(pj_path, rbu_path, work, inf):
    """Rachas rápidas en una sola mano (rojo/amarillo o verde/azul) -> se reparten entre las dos (ver manos.py).
    El proyecto tal cual salió del conversor se guarda en historial/ por si se quiere volver a él desde el editor."""
    import copy, manos, proyecto as P
    pj = json.load(open(pj_path, encoding="utf-8"))
    nuevo = copy.deepcopy(pj)
    r = manos.repartir_proyecto(nuevo, P.mapa_tiempo(nuevo))
    if not r:
        inf.info("manos: no hay rachas rápidas en una sola mano")
        return
    hist = os.path.join(work, "historial"); os.makedirs(hist, exist_ok=True)
    shutil.copy(pj_path, os.path.join(hist, "proyecto_importado_sin_repartir.json"))
    data, _, _ = P.compilar(copy.deepcopy(nuevo))
    open(rbu_path, "wb").write(data)
    json.dump(nuevo, open(pj_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    niv = ["Fácil", "Medio", "Difícil", "Experto"]; nom = {"drums": "batería", "bass": "bajo", "guitar": "guitarra", "vocals": "voz"}
    inf.info(f"manos: {sum(r.values())} notas de rachas rápidas en una sola mano repartidas entre las dos ("
             + ", ".join(f"{nom[k]} {niv[lv]} {c}" for (lv, k), c in sorted(r.items(), key=lambda x: (-x[0][0], x[0][1])))
             + "); sin repartir: historial\\proyecto_importado_sin_repartir.json")


def pistas_sin_partitura(src, tiene_mid):
    """Instrumentos que la partitura de origen NO trae (charteados a mano). En un .chart la voz nunca viene, y la
    batería solo si hay [ExpertDrums]; hasta ahora esos huecos los rellenaba autochart (reglas)."""
    falta = []
    if tiene_mid:
        import mido
        mid = mido.MidiFile(os.path.join(src, "notes.mid"), clip=True)
        con_notas = set()
        for t in mid.tracks:
            name = next((x.name for x in t if x.type == "track_name"), "")
            if any(x.type == "note_on" and x.velocity > 0 for x in t): con_notas.add(name)
        for k, part in (("drums", "PART DRUMS"), ("bass", "PART BASS"), ("guitar", "PART GUITAR"), ("vocals", "PART VOCALS")):
            if part not in con_notas and part + " GHL" not in con_notas: falta.append(k)      # GHL = Guitar Hero Live
    else:
        import chart2rbu as C
        _, secs = C.parse_chart(os.path.join(src, "notes.chart"))
        hay = lambda sec, ghl=False: bool(C.read_notes(secs.get(sec, []), ghl)[0])
        if not any(re.match(r"N\s", l.split("=", 1)[-1].strip()) for l in secs.get("ExpertDrums", [])): falta.append("drums")
        if not (hay("ExpertDoubleBass") or hay("ExpertGHLBass", True)): falta.append("bass")
        if not (hay("ExpertSingle") or hay("ExpertGHLGuitar", True)): falta.append("guitar")
        falta.append("vocals")
    return falta


def preguntar_si(texto, modo, inf):
    """modo: 'si', 'no', 'preguntar' (por consola; sin consola = no) o 'preguntar_si' (sin consola = sí)."""
    if modo in ("si", "no"): return modo == "si"
    if not sys.stdin or not sys.stdin.isatty():
        if modo == "preguntar_si": return True
        inf.aviso(texto + " -> no se puede preguntar (sin consola): NO. Usa --crear-pistas si")
        return False
    while True:
        try:
            r = input("\n>>> " + texto + " [S/n] ").strip().lower()
        except EOFError:                                  # consola sin entrada (redirigida): lo de por defecto
            return modo == "preguntar_si"
        if r in ("", "s", "si", "sí", "y"): return True
        if r in ("n", "no"): return False


# CATEGORÍA de la canción en la lista del juego (cabecera del .rbu -> el plugin la pone en la entrada: diccionario 359 + n)
CATEGORIAS = ["Calentamiento", "Aprendiz", "Sólido", "Moderado", "Desafiante", "Pesadilla", "Imposible"]
# GÉNERO en la lista del juego: índice 0..19 = diccionario 371+ (mismo orden que chart2rbu.GENRES; 16 = rock)
GENEROS = ["Alternativo", "Blues", "Rock clásico", "Country", "Emo", "Fusión", "Glam", "Grunge", "Indie rock", "Jazz",
           "Metal", "Novedad", "Nu-metal", "Pop-rock", "Progresivo", "Punk", "Rock", "Rock sureño", "Urbano", "Otros"]
# ÉPOCA en la lista del juego: 0..4 = diccionario 366+ (chart2rbu: <1970, 70s, 80s, 90s, 2000+)
EPOCAS = ["Años 60 (y antes)", "Años 70", "Años 80", "Años 90", "Años 2000 (y después)"]


PREVIEW_S = 30


def inicio_preview(st, dur):
    """Inicio de la vista previa (s), dentro de la canción (30 s completos si cabe)."""
    return max(0.0, min(float(st), dur - PREVIEW_S - 1))


def hacer_preview(mezcla, st, work, nombre):
    """30 s de la mezcla desde st (s), con fundidos -> <work>/<nombre>_PREVIEW.AT3 (ATRAC3plus estéreo). -> ruta."""
    st = inicio_preview(st, len(mezcla) / SR)
    clip = np.asarray(mezcla[int(st * SR):int(st * SR) + PREVIEW_S * SR], dtype="float64").copy()
    if clip.ndim == 1: clip = clip[:, None]
    if clip.shape[1] == 1: clip = np.repeat(clip, 2, axis=1)       # pistas mono -> estéreo
    fi, fo = min(SR, len(clip) // 4), min(2 * SR, len(clip) // 4)
    if fi: clip[:fi] *= np.linspace(0, 1, fi)[:, None]
    if fo: clip[-fo:] *= np.linspace(1, 0, fo)[:, None]
    clip *= 0.95 / max(np.abs(clip).max(), 1e-9)
    pw = os.path.join(work, "preview.wav")
    sf.write(pw, clip, SR, subtype="PCM_16")
    oma = os.path.join(work, "preview_raw.oma")
    run([ATRACDENC, "-e", "atrac3plus", "-i", pw, "-o", oma])
    prev_path = os.path.join(work, nombre + "_PREVIEW.AT3")
    run([sys.executable, "-I", os.path.join(HERE, "atm.py"), "preview", oma,
         os.path.join(HERE, "ref_preview_header.at3"), prev_path])
    for x in (pw, oma):
        try: os.remove(x)
        except OSError: pass
    return prev_path


# CÍRCULOS de dificultad por pista en la lista del juego (0..6, 6 = cuernos). Orden en la cabecera del .rbu:
# batería, guitarra, bajo, voz, banda (pj["dificultades"]).
CIRC_IDX = {"band": 4, "guitar": 1, "bass": 2, "drums": 0, "vocals": 3}
CIRC_NOMBRES = {"band": "banda", "guitar": "guitarra", "bass": "bajo", "drums": "batería", "vocals": "voz"}
CIRCULOS = {}           # --circulos band=4,guitar=5,...


def parse_circulos(txt):
    out = {}
    for parte in (txt or "").replace(";", ",").split(","):
        if not parte.strip(): continue
        k, _, v = parte.partition("=")
        k = k.strip().lower()
        if k not in CIRC_IDX or not v.strip().isdigit() or not 0 <= int(v) <= 6:
            raise ValueError(f"--circulos: «{parte.strip()}» no vale (instrumento band/guitar/bass/drums/vocals = 0..6)")
        out[k] = int(v)
    return out


def aplicar_circulos(td, circ):
    td = list(td)
    for k, v in circ.items():
        td[CIRC_IDX[k]] = v
    return td


def elegir_categoria(actual, forzada, inf):
    """-> categoría 0..6. --categoria manda; si no, se pregunta por consola (Intro = la actual); sin consola, la actual."""
    if forzada is not None:
        return max(0, min(6, forzada - 1))
    if not sys.stdin or not sys.stdin.isatty():
        return actual
    print()
    print(">>> Categoría de la canción en la lista del juego:")
    for i, n in enumerate(CATEGORIAS):
        print(f"      {i + 1}. {n}" + ("   <- actual" if i == actual else ""))
    while True:
        try:
            r = input(f">>> Número (1-7, Intro = {actual + 1} {CATEGORIAS[actual]}): ").strip()
        except EOFError:
            return actual
        if not r: return actual
        if r.isdigit() and 1 <= int(r) <= 7: return int(r) - 1


def crear_pistas_que_faltan(src, tiene_mid, pistas, pj_path, rbu_path, modo, inf):
    """Pregunta, por cada pista que no trae la partitura de origen, si la crea el modelo entrenado (completar.py)."""
    import completar as CP, proyecto as P
    falta = pistas_sin_partitura(src, tiene_mid)
    if not falta:
        inf.info("la partitura de origen trae las 4 pistas"); return
    pj = json.load(open(pj_path, encoding="utf-8"))
    cambio = False
    for k in falta:
        nom = CP.NOMBRES[k]
        antes = "una nota muda de relleno" if CP.falta_en_proyecto(pj, k) else "una versión automática por reglas"
        if CP.modelo_disponible(k) is None:
            inf.aviso(f"la partitura no trae {nom} y no hay modelo entrenado para crearla (se queda {antes})"); continue
        if not CP.hay_audio(pistas.get(k, [])):
            inf.aviso(f"la partitura no trae {nom} y tampoco hay audio separado de {nom} (prueba con --demucs);"
                      f" se queda {antes}"); continue
        if not preguntar_si(f"La partitura no trae {nom.upper()}. ¿Quieres que la cree el modelo entrenado con las "
                            f"canciones oficiales? (si no, se queda {antes})", modo, inf):
            inf.info(f"{nom}: se queda {antes}"); continue
        pj["exigencia"] = EXIGENCIA
        pj["sencillez"] = dict(SENCILLEZ)
        CP.generar(pj, k, pistas[k], SR, inf.info); cambio = True
        aplicar_sencillez(pj, pistas, [k], inf)
    if cambio:
        data, avisos, _ = P.compilar(pj)
        for x in avisos: inf.info(x)
        json.dump(pj, open(pj_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        open(rbu_path, "wb").write(data)


PARA_DECK = os.path.join(ROOT, "RELEASES" if PORTATIL else "PARA LA DECK")   # zips de canciones para la consola
PLUGIN_DIR = os.path.join(ROOT, "MAIN PLUGIN") if PORTATIL else PARA_DECK      # plugin + LÉEME
PLUGIN_NOMBRE = "Plugins (instalar una vez).zip" if PORTATIL else "Plugin (solo la primera vez).zip"
PLUGIN_ZIP = os.path.join(ROOT, "dist", "rbcustoms_plugin.zip")
# en la portátil el zip del plugin lleva también el multijugador (rbmulti): usuario 2026-12-10, «MAIN PLUGIN dos veces lo mismo»
LEEME_MULTI = """
   El mismo zip trae también el MULTIJUGADOR (PSP/PLUGINS/rbmulti/): en el menú principal del juego sale la fila
   «MULTIJUGADOR» (donde estaba la tienda). Para jugar a dos, las DOS consolas tienen que tener este zip puesto;
   si el otro no tiene una custom, se le pasa sola. Las consolas se encuentran solas en la red de casa (la misma
   Wi-Fi): hace falta la red activada en PPSSPP (Ajustes > Redes > WLAN), pero ninguna IP ni servidor.

   MÁS FÁCIL: copia esta carpeta entera y ejecuta el instalador; descomprime el zip y activa «Plugins» y la red:
   - Steam Deck / Linux: «Instalar en Steam Deck o Linux.sh» (en el Escritorio de la Deck: clic derecho >
     Ejecutar en Konsole, o en una terminal: bash "Instalar en Steam Deck o Linux.sh"). Con PPSSPP cerrado.
   - Windows: doble clic en «Instalar en Windows.bat». Con PPSSPP cerrado."""
LEEME_DECK = """CÓMO PASAR LAS CANCIONES A PPSSPP (Rock Band Unplugged EUR, ULES01243) — en PC, Steam Deck o Android
=========================================================================================================

SI PPSSPP ESTÁ EN ESTE MISMO PC: no hace falta nada de esto. Abre «Abrir Rock Band Customs.bat» y usa
«3 · Pasar a PPSSPP»: copia el plugin y las canciones solo.

SI JUEGAS EN OTRO SITIO (Steam Deck, Android, otro PC): solo se copian el plugin y los .zip de las canciones
({rel}). Lo demás se queda en el PC. Pásalos con un USB, la tarjeta SD, un cable o la red.

La carpeta «memstick» es la tarjeta de memoria de PPSSPP: la que tiene dentro la carpeta PSP
(PSP/GAME, PSP/SAVEDATA...). En PPSSPP: Ajustes > Sistema > Carpeta de la memstick, para ver dónde está.
En Android suele ser el almacenamiento interno (la carpeta PSP está en la raíz).

1. SOLO LA PRIMERA VEZ: el plugin
   Descomprime «{plugin}» en la memstick (que se una con la carpeta PSP que ya hay).
   Queda PSP/PLUGINS/rbcustoms/. En PPSSPP: Ajustes > Sistema > activar «Plugins» si no lo está.{extra}

2. CADA CANCIÓN
   Descomprime su .zip («Título - Artista.zip», en {rel}) en la memstick, igual que el plugin.
   Queda PSP/GAME/ULES01243/MUSIC/Z<NOMBRE>/ con 4 ficheros.
   Si la canción ya estaba (la has retocado en el editor), di que SÍ a sustituir los ficheros.

3. Arranca el juego desde el menú (no desde un estado guardado): las canciones nuevas salen en la lista.

Para quitar una canción: borra su carpeta PSP/GAME/ULES01243/MUSIC/Z<NOMBRE>/.
"""


def _nombre_fichero(t):
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", t).strip(" .")
    return t[:80] or "cancion"


def preparar_para_deck():
    """Carpeta del plugin con las instrucciones (MAIN PLUGIN / PARA LA DECK) y la de canciones (sin tocarlas)."""
    os.makedirs(PARA_DECK, exist_ok=True); os.makedirs(PLUGIN_DIR, exist_ok=True)
    rel = "la carpeta RELEASES" if PORTATIL else "esta carpeta"
    open(os.path.join(PLUGIN_DIR, "LÉEME - cómo pasarlas a la Deck.txt"), "w", encoding="utf-8-sig",
         newline="\r\n").write(LEEME_DECK.format(rel=rel, plugin=PLUGIN_NOMBRE, extra=LEEME_MULTI if PORTATIL else ""))
    dst = os.path.join(PLUGIN_DIR, PLUGIN_NOMBRE)
    if os.path.exists(PLUGIN_ZIP) and (not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(PLUGIN_ZIP)):
        shutil.copy2(PLUGIN_ZIP, dst)


def empaquetar(nombre, final):
    """carpeta final -> «PARA LA DECK/<Título> - <Artista>.zip» con la ruta de la memstick (sustituye el zip
    anterior de esa misma canción aunque haya cambiado de título)."""
    preparar_para_deck()
    titulo, artista = nombre, ""
    try:
        pj = json.load(open(os.path.join(CANCIONES, nombre, "proyecto.json"), encoding="utf-8"))
        titulo, artista = pj.get("titulo") or nombre, pj.get("artista") or ""
    except Exception:
        pass
    base = _nombre_fichero(f"{titulo} - {artista}" if artista else titulo)
    clave = f"PSP/GAME/ULES01243/MUSIC/{nombre}/"
    otros = {}                                        # zips de OTRAS canciones con el mismo nombre de fichero
    for f in os.listdir(PARA_DECK):
        if not f.lower().endswith(".zip") or f in (PLUGIN_NOMBRE, "Plugin (solo la primera vez).zip"): continue
        try:
            with zipfile.ZipFile(os.path.join(PARA_DECK, f)) as z:
                propio = any(x.startswith(clave) for x in z.namelist())
        except Exception:
            continue
        if propio: os.remove(os.path.join(PARA_DECK, f))
        else: otros[f.lower()] = True
    zpath = os.path.join(PARA_DECK, base + ".zip")
    if os.path.basename(zpath).lower() in otros:      # mismo título que otra canción: se distingue por el nombre
        zpath = os.path.join(PARA_DECK, f"{base} ({nombre}).zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(final)):
            z.write(os.path.join(final, f), clave + f)
    return zpath


# ------------------------------------------------------------------------------------------------ desde el juego
def importar_desde_juego(src, a, inf, t0):
    """Canción ya compilada (Z<N>/ con .rbu + .ATM, o su zip) -> proyecto del editor (desde_juego.py). La partitura
    es la suya tal cual (nada de modelo ni reglas) y el audio el de su .ATM; se queda con su nombre de carpeta (el id
    del juego es el CRC32 del nombre: así conserva puntuaciones y el multijugador la reconoce)."""
    import desde_juego as D
    inf.paso("1. Canción del juego")
    car = D.carpeta_de(src, os.path.join(ROOT, "Canciones", "_convertidas"))
    if not car:
        print("ERROR: no encuentro el .rbu y el .ATM de la canción"); return 1
    n_orig = D._rbu_en(car)[0].upper()
    nombre = (a.nombre or n_orig).upper()
    if not re.fullmatch(r"Z[A-Z0-9]{1,18}", nombre):
        nombre = nombre_auto(nombre)
    work = os.path.join(CANCIONES, nombre)
    pj_viejo = os.path.join(work, "proyecto.json")
    if os.path.exists(pj_viejo) and not a.nombre:
        try: org = json.load(open(pj_viejo, encoding="utf-8")).get("origen", "")
        except Exception: org = ""
        if os.path.normcase(os.path.abspath(org or "")) != os.path.normcase(os.path.abspath(src)):
            print(f"ERROR: ya tienes una canción {nombre} en el editor (de «{org}»). Para no pisarla, bórrala antes en el "
                  f"editor o importa esta con otro nombre: --nombre {nombre[:17]}2  (con otro nombre el juego la trata "
                  "como canción nueva)")
            return 1
    try:
        r = D.importar(car, nombre, work, lab_music=LAB_MUSIC if a.lab and os.path.isdir(os.path.join(ROOT, "lab")) else None,
                       informar=inf.info, origen=src)
    except (ValueError, RuntimeError, OSError) as e:
        print(f"ERROR: {e}"); return 1
    pj = r["pj"]
    if nombre != n_orig:
        inf.aviso(f"nombre en el juego {nombre} (era {n_orig}): el juego la trata como canción distinta")
    if r["sin_beatmatch"]:                             # sin BEATMATCH: la plantilla, con estrellas y efectos del proyecto
        if not buscar_plantilla():
            print(FALTA_PLANTILLA.format(dst=os.path.dirname(TEMPLATE))); return 1
        import estrellas, efectos_juego
        bm = os.path.join(r["final"], "BEATMATCH.STR.EDAT"); shutil.copy(TEMPLATE, bm)
        estrellas.escribir(bm, pj); efectos_juego.escribir(bm, pj.get("efectos", []))
        inf.aviso("no traía BEATMATCH.STR.EDAT: puesto el de la plantilla (estrellas recalculadas)")
    if r["sin_preview"]:
        inf.aviso("no traía vista previa: pon dónde empieza en el editor (panel Canción) y guarda")
    # lo que se pide al importar (categoría, género, época, círculos): solo si se elige; si no, lo de la canción
    cambia = False
    if a.categoria is not None:
        pj["banda"] = a.categoria - 1; pj["dificultades"][4] = a.categoria - 1; cambia = True
    if a.genero is not None: pj["genero"] = a.genero; cambia = True
    if a.epoca is not None: pj["epoca"] = a.epoca; cambia = True
    if CIRCULOS:
        pj["dificultades"] = aplicar_circulos(list(pj["dificultades"]), CIRCULOS); cambia = True
    if cambia:
        import proyecto as P
        json.dump(pj, open(pj_viejo, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        data = P.compilar(json.loads(json.dumps(pj)))[0]
        for d in (work, r["final"]):
            open(os.path.join(d, nombre + ".rbu"), "wb").write(data)
        lab = os.path.join(LAB_MUSIC, nombre)
        if a.lab and os.path.isdir(lab): shutil.copy(os.path.join(work, nombre + ".rbu"), lab)
        inf.info("categoría/género/época/círculos cambiados como elegiste")
    rbu = leer_rbu(os.path.join(work, nombre + ".rbu"))
    ok = comprobar_rbu(rbu, r["audio_s"], inf)
    zpath = empaquetar(nombre, r["final"])
    inf.info(f"{os.path.basename(PARA_DECK)}: {os.path.basename(zpath)}")
    estado = "CON ERRORES" if (inf.errores or not ok) else ("LISTA, con avisos" if inf.avisos else "LISTA")
    cab = [f"# Importación (canción del juego): {pj['titulo']} — {pj['artista']}  [{nombre}]",
           f"Estado: {estado}   ({len(inf.avisos)} avisos, {len(inf.errores)} errores, {time.time() - t0:.0f} s)",
           f"Origen: {src}"]
    open(os.path.join(work, "INFORME.txt"), "w", encoding="utf-8").write("\n".join(cab + inf.lineas) + "\n")
    json.dump({"nombre": nombre, "titulo": pj["titulo"], "artista": pj["artista"], "origen": src, "audio_s": r["audio_s"],
               "estado": estado, "avisos": inf.avisos, "errores": inf.errores, "desde_juego": True},
              open(os.path.join(work, "importacion.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n{'=' * 60}\n{estado}: {nombre}  ->  {zpath}\nInforme: {os.path.join(work, 'INFORME.txt')}\n"
          "Para retocarla o pasarla a PPSSPP: «Abrir Rock Band Customs.bat»")
    return 1 if inf.errores else 0


# ------------------------------------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser(description="Importador de canciones para Rock Band Unplugged (rbcustoms)")
    ap.add_argument("src", nargs="?", default="", help="carpeta de la canción (notes.mid o notes.chart + audio + song.ini), o un audio suelto "
                    "(.mp3, .ogg, .wav…): entonces la partitura la escribe el transcriptor entrenado con los oficiales")
    ap.add_argument("--titulo", help="(audio suelto) título; por defecto, del nombre del fichero «Artista - Título»")
    ap.add_argument("--artista", help="(audio suelto) artista")
    ap.add_argument("--nombre", help="nombre de carpeta en el juego (Z + letras/números, máx. 19); por defecto, del título")
    ap.add_argument("--lab", action="store_true", help="instalar también en la memstick del laboratorio")
    ap.add_argument("--sin-preview", action="store_true", help="no generar la vista previa")
    ap.add_argument("--forzar", action="store_true", help="rehacer la codificación aunque exista")
    ap.add_argument("--conservar-intermedios", action="store_true",
                    help="no borrar al terminar las pistas de Demucs, los decodificados ni los ATRAC3 estéreo")
    ap.add_argument("--repartir-manos", action="store_true", help="repartir entre las dos manos las rachas rápidas de una sola (manos.py)")
    ap.add_argument("--demucs", action="store_true", help="separar con Demucs aunque haya pistas de estudio")
    ap.add_argument("--separador", choices=("demucs", "roformer"),
                    help="separador de instrumentos: roformer (por defecto, más preciso; GPU si está comprobada) o "
                         "demucs (rápido, ~2 min en CPU)")
    ap.add_argument("--comparar", action="store_true",
                    help="con --separador: la canción sale con nombre propio (Z…D / Z…R) y «[Demucs]»/«[RoFormer]» en "
                         "el título, para tener las dos versiones a la vez")
    ap.add_argument("--cpu", action="store_true", help="no usar la GPU aunque esté disponible")
    ap.add_argument("--teclado", choices=("auto", "si", "no"), default="auto",
                    help="(paquete rb3con) usar la partitura de teclado como guitarra: auto = si no hay guitarra (pregunta)")
    ap.add_argument("--categoria", type=int, choices=range(1, 8), metavar="1-7",
                    help="categoría en la lista del juego: 1 Calentamiento, 2 Aprendiz, 3 Sólido, 4 Moderado, 5 Desafiante, "
                         "6 Pesadilla, 7 Imposible (si no, se pregunta al final; Intro = la de la canción)")
    ap.add_argument("--genero", type=int, choices=range(0, 20), metavar="0-19",
                    help="género en la lista del juego: " + ", ".join(f"{i} {g}" for i, g in enumerate(GENEROS))
                         + " (si no, el de la canción; un audio suelto queda en Rock)")
    ap.add_argument("--epoca", type=int, choices=range(0, 5), metavar="0-4",
                    help="época en la lista del juego: " + ", ".join(f"{i} {e}" for i, e in enumerate(EPOCAS))
                         + " (si no, la del año de la canción; un audio suelto queda en los 2000)")
    ap.add_argument("--preview-inicio", type=float, metavar="SEG",
                    help="segundo de la canción donde empieza la vista previa (30 s) de la lista del juego")
    ap.add_argument("--circulos", default="",
                    help="círculos de dificultad que salen en la lista del juego, de 0 a 6 (6 = cuernos): "
                         "p. ej. --circulos band=4,guitar=5,bass=3,drums=4,vocals=2 (los que no pongas: los de la canción; "
                         "la banda, si no la pones, sigue a la categoría)")
    ap.add_argument("--exigencia", type=float, default=1.0,
                    help="notas que crea el modelo: 1 = equilibrio (por defecto); de 1 a 1,5 quita las más dudosas "
                         "(p. ej. notas de más por la distorsión); de 0,5 a 1 deja entrar más (si se le escapan notas)")
    ap.add_argument("--dificultad", default="",
                    help="pistas que crea el modelo, por instrumento, de -13 (más sencilla) a 3 (más completa); 0 = tal cual. "
                         "P. ej. --dificultad guitar=-4,drums=-2,bass=0,vocals=1")
    ap.add_argument("--bpm", type=float, help="(audio suelto) tempo aproximado si el detectado sale a la mitad o al doble "
                    "(p. ej. --bpm 172): se corrige al doble/mitad más cercano")
    ap.add_argument("--crear-pistas", choices=("preguntar", "si", "no"), default="preguntar",
                    help="pistas que no trae la partitura (p. ej. la voz): ¿las crea el modelo entrenado? (por defecto pregunta)")
    ap.add_argument("--arrastrado", action="store_true",
                    help="(lo usan los .bat) leer la ruta arrastrada de la línea de órdenes original (nombres con & ^ %%)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    global EXIGENCIA
    if not 0.5 <= a.exigencia <= 1.5:
        print(f"ERROR: la exigencia tiene que estar entre 0,5 y 1,5 (has puesto {a.exigencia})"); return 1
    EXIGENCIA = a.exigencia
    global SENCILLEZ
    import sencillez as SZ
    SENCILLEZ = SZ.parse(a.dificultad)
    global CIRCULOS
    try:
        CIRCULOS = parse_circulos(a.circulos)
    except ValueError as e:
        print("ERROR: " + str(e)); return 1
    if CPU_LIMITE:
        print(f"   uso del procesador limitado: {CPU_LIMITE[0]} de {CPU_LIMITE[1]} hilos", flush=True)
    larga = aviso_ruta_larga()
    if larga:
        print(larga + "\n(Sigo, pero sin descargar lo de la tarjeta gráfica.)\n")
    src = a.src
    if a.arrastrado:
        src = ruta_arrastrada() or src
    src = os.path.abspath(src) if src else ""
    if not src or not os.path.exists(src):
        print(f"ERROR: no encuentro «{src}». Arrastra encima del .bat el fichero de audio (mp3, ogg, flac, wav) "
              "o la carpeta de la canción.")
        return 1
    inf = Informe()
    t0 = time.time()
    es_rb3con = False
    if os.path.isfile(src):
        with open(src, "rb") as fh: es_rb3con = fh.read(4) in (b"CON ", b"LIVE")
    if es_rb3con:                                                # paquete de Rock Band 3 (Xbox 360): -> carpeta normal
        try:
            import rb3con                                        # solo si hace falta (2026-11-28: a un amigo le faltaba)
        except ImportError:
            print("ERROR: para importar paquetes de Rock Band 3 falta tools\\rb3con.py (cópialo de la versión nueva)")
            return 1
        dst = rb3con.carpeta_convertida(src, os.path.join(ROOT, "Canciones"))
        print(f"Paquete de Rock Band 3: extrayendo partitura y audio en {dst} …", flush=True)
        try:
            r = rb3con.a_carpeta(src, dst, teclado_como_guitarra=None if a.teclado == "auto" else a.teclado == "si")
            if r["teclado_como_guitarra"] and a.teclado == "auto" and not preguntar_si(
                    "La canción no trae guitarra, pero sí TECLADO. ¿Usar el teclado como guitarra?", "preguntar_si", inf):
                r = rb3con.a_carpeta(src, dst, teclado_como_guitarra=False)
        except ValueError as e:
            print(f"ERROR: {e}"); return 1
        print(f"  «{r['titulo']}» de {r['artista']}: audio {', '.join(r['pistas_audio'])}"
              + (f" (en silencio, se separará: {', '.join(r['en_silencio'])})" if r["en_silencio"] else "")
              + ("; teclado como guitarra" if r["teclado_como_guitarra"] else ""), flush=True)
        src = dst
    try:                                           # canción YA COMPILADA para el juego (carpeta Z… o su zip), 2026-12-09
        import desde_juego
    except ImportError:
        desde_juego = None
    if desde_juego and desde_juego.es_cancion_juego(src):
        return importar_desde_juego(src, a, inf, t0)
    if not buscar_plantilla():                     # antes de nada: sin ella no se puede terminar la canción
        os.makedirs(os.path.dirname(TEMPLATE), exist_ok=True)
        print(FALTA_PLANTILLA.format(dst=os.path.dirname(TEMPLATE)))
        return 1

    # 1. qué hay en la carpeta ---------------------------------------------------------------------
    inf.paso("1. Carpeta de origen")
    es_audio = os.path.isfile(src) and os.path.splitext(src)[1].lower() in AUDIO_EXT
    if es_audio:
        tit, art = titulo_artista_de_fichero(src)
        ini = {"name": a.titulo or tit, "artist": a.artista or art}
        tiene_mid = tiene_chart = False
    else:
        ini = parse_ini(os.path.join(src, "song.ini"))
        tiene_mid = os.path.exists(os.path.join(src, "notes.mid"))
        tiene_chart = os.path.exists(os.path.join(src, "notes.chart"))
        if not (tiene_mid or tiene_chart):
            raise SystemExit("ERROR: no hay notes.mid ni notes.chart en " + src)
    titulo = ini.get("name", os.path.basename(src))
    nombre = (a.nombre or nombre_auto(titulo)).upper()
    global SEPARADOR
    etiqueta = None
    global USAR_GPU
    USAR_GPU = not a.cpu
    if a.separador:
        SEPARADOR = a.separador
    if a.separador and a.comparar:
        etiqueta = "RoFormer" if a.separador == "roformer" else "Demucs"
        nombre = nombre[:18] + etiqueta[0]
    if not re.fullmatch(r"Z[A-Z0-9]{1,18}", nombre):
        raise SystemExit(f"ERROR: nombre '{nombre}' no válido (Z + letras/números, máx. 19 caracteres)")
    inf.info(f"'{titulo}' — {ini.get('artist', '?')} ({ini.get('year', '?')}, {ini.get('genre', '?')})")
    if es_audio and not (a.titulo or a.artista):
        inf.info("título y artista sacados del nombre del fichero: si están mal o al revés, cámbialos en el editor "
                 "(sección «Canción»)")
    inf.info("partitura: " + ("TRANSCRITA desde el audio (modelos entrenados con las canciones oficiales)" if es_audio else
                               "notes.mid (Rock Band, 4 dificultades a mano)" if tiene_mid else "notes.chart (Clone Hero)"))
    inf.info(f"nombre en el juego: {nombre}  (id = CRC32 del nombre: si lo cambias, el juego la trata como canción nueva)")
    if not ini and not es_audio:
        inf.aviso("sin song.ini: título/artista/género por defecto")
    delay = float(ini.get("delay", 0) or 0)
    if delay:
        inf.aviso(f"song.ini trae delay = {delay:g} ms y NO se aplica: si notas y audio van desfasados, es esto")
    if tiene_chart and not tiene_mid:
        m = re.search(r"\[Song\]\s*\{[^}]*?Offset\s*=\s*([-\d.]+)", open(os.path.join(src, "notes.chart"),
                      encoding="utf-8-sig", errors="replace").read())
        if m and float(m.group(1)) != 0:
            inf.aviso(f"el .chart trae Offset = {m.group(1)} s y NO se aplica: si notas y audio van desfasados, es esto")
    work = os.path.join(CANCIONES, nombre)
    os.makedirs(work, exist_ok=True)

    # 2. audio --------------------------------------------------------------------------------------
    inf.paso("2. Audio")
    if es_audio:
        pistas, mezcla, found, separadas = preparar_audio_suelto(src, work, inf)
    else:
        pistas, mezcla, found, separadas = preparar_audio(src, work, inf, a.demucs)

    # 3. partitura (primera pasada: saber dónde acaba) -------------------------------------------------
    inf.paso("3. Partitura")
    rbu_path = os.path.join(work, nombre + ".rbu")
    pj_path = os.path.join(work, "proyecto.json")
    if es_audio:
        fin_s = partitura_transcrita(pistas, mezcla, ini, src, pj_path, rbu_path, inf, a.bpm)
        conv = None
    elif tiene_mid:
        conv = [VPY, "-I", os.path.join(HERE, "rbmid2rbu.py"), src, rbu_path]
    else:
        wavs_ac = os.path.join(work, "autochart_in")
        os.makedirs(wavs_ac, exist_ok=True)
        for k in ("drums", "vocals"):
            sf.write(os.path.join(wavs_ac, k + ".wav"), pistas[k], SR, subtype="PCM_16")
        auto = os.path.join(work, "auto")
        inf.info("batería y voz automáticas desde el audio (autochart)…")
        run([VPY, "-I", os.path.join(HERE, "autochart.py"), src, wavs_ac, auto])
        conv = [VPY, "-I", os.path.join(HERE, "chart2rbu.py"), src, rbu_path,
                "--drums", os.path.join(auto, "drums.json"), "--vocals", os.path.join(auto, "vocals.json")]
    if conv:
        out = run(conv)
        m = re.search(r"final de la partitura.*?: ([\d.]+) s", out)
        fin_s = float(m.group(1)) if m else 0.0
        for l in out.splitlines():
            if l.startswith("AVISO") or "recortadas" in l or "fundidos" in l or "[Expert" in l:
                inf.info(l.strip())

    # 4. pistas mono --------------------------------------------------------------------------------
    inf.paso("4. Pistas para el juego")
    audio_s = escribir_pistas(pistas, os.path.join(work, "wav"), fin_s + 5.5, inf)
    if conv:
        out = run(conv + ["--audio-seconds", f"{audio_s:.3f}", "--proyecto", pj_path])   # 2.ª pasada: margen + proyecto
    if not es_audio:                                      # pistas que no trae la partitura: ¿las crea el modelo?
        crear_pistas_que_faltan(src, tiene_mid, pistas, pj_path, rbu_path, a.crear_pistas, inf)
    if a.repartir_manos:                                  # desactivado por defecto: se hace a mano en el editor
        repartir_manos(pj_path, rbu_path, work, inf)
    if etiqueta and not separadas:
        inf.aviso(f"la carpeta trae las pistas de estudio: NO se ha separado con nada (usa un audio suelto para comparar)")
    if etiqueta:                                          # versión de comparación: etiqueta en el título
        import proyecto as P
        pj = json.load(open(pj_path, encoding="utf-8"))
        if not pj.get("titulo", "").endswith(f"[{etiqueta}]"):
            pj["titulo"] = f"{pj.get('titulo') or titulo} [{etiqueta}]"
            json.dump(pj, open(pj_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            open(rbu_path, "wb").write(P.compilar(json.loads(json.dumps(pj)))[0])
        inf.info(f"versión para comparar: separada con {etiqueta}, título «{pj['titulo']}», carpeta {nombre}")
    rbu = leer_rbu(rbu_path)

    # 5. comprobaciones de la partitura --------------------------------------------------------------
    inf.paso("5. Comprobaciones")
    ok = comprobar_rbu(rbu, audio_s, inf)
    if len(rbu["title"].encode("utf-8")) >= 47 or len(rbu["artist"].encode("utf-8")) >= 47:
        inf.aviso("título o artista recortado a 47 bytes")

    # 6. ATRAC3 + ATM -------------------------------------------------------------------------------
    inf.paso("6. Codificación ATRAC3 y .ATM")
    at3 = os.path.join(work, "at3")
    os.makedirs(at3, exist_ok=True)
    ref = os.path.join(HERE, "ref_header.at3")

    def codificar(k):
        lp2 = os.path.join(at3, k + "_lp2.at3")
        mono = os.path.join(at3, k + ".at3")
        wav = os.path.join(work, "wav", k + ".wav")
        if a.forzar or not os.path.exists(mono) or os.path.getmtime(mono) < os.path.getmtime(wav):
            run([ATRACDENC, "-e", "atrac3", "-i", wav, "-o", lp2])
            run([sys.executable, "-I", os.path.join(HERE, "atm.py"), "at3mono", lp2, ref, mono])
        return k

    t1 = time.time()
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(codificar, ORDER))
    atm_path = os.path.join(work, nombre + ".ATM")
    try: os.remove(os.path.join(work, "volumen_aplicado.txt"))     # audio nuevo: el volumen del editor vuelve a 0
    except OSError: pass
    run([sys.executable, "-I", os.path.join(HERE, "atm.py"), "build"]
        + [os.path.join(at3, k + ".at3") for k in ORDER] + [atm_path])
    inf.info(f"5 pistas ATRAC3 mono 66 kbps en {time.time() - t1:.0f} s; .ATM {os.path.getsize(atm_path) / 1e6:.1f} MB "
             "(verificado ida y vuelta)")

    # 7. vista previa -------------------------------------------------------------------------------
    prev_path = None; prev_st = None
    if not a.sin_preview:
        inf.paso("7. Vista previa (30 s)")
        dur = len(mezcla) / SR
        st = float(ini.get("preview_start_time", -1) or -1) / 1000
        if a.preview_inicio is not None and 0 <= a.preview_inicio < dur:
            st = inicio_preview(a.preview_inicio, dur)
            inf.info(f"desde {int(st // 60)}:{st % 60:04.1f} (elegido por ti)")
        elif st < 0 or st + 30 > dur:
            st = max(0.0, min(dur * 0.35, dur - 31))
            inf.info(f"sin preview_start_time válido: empieza al 35 % ({int(st // 60)}:{st % 60:04.1f})")
        else:
            inf.info(f"desde {int(st // 60)}:{st % 60:04.1f} (preview_start_time del song.ini)")
        prev_st = st
        prev_path = hacer_preview(mezcla, st, work, nombre)
        inf.info("ATRAC3plus estéreo con fundidos (sin probar aún en el juego)")

    # 7b. categoría (Calentamiento ... Imposible) ------------------------------------------------------
    pjc = json.load(open(pj_path, encoding="utf-8"))
    actual = max(0, min(6, int(pjc.get("banda", 3))))
    cat = elegir_categoria(actual, a.categoria, inf)
    td = list(pjc["dificultades"])
    td[4] = cat                                        # la banda sigue a la categoría salvo que se elija aparte
    td = aplicar_circulos(td, CIRCULOS)
    if prev_st is not None:
        pjc["preview_s"] = round(prev_st, 2)          # el editor lo muestra y lo deja cambiar
    if True:                                           # (barato: recompila siempre)
        import proyecto as P
        pjc["banda"] = cat; pjc["dificultades"] = td
        P.poner_fin_audio(pjc, atm_path)          # fin del audio en la cabecera (sin parón al final, rbcustoms 0.7)
        if a.genero is not None: pjc["genero"] = a.genero
        if a.epoca is not None: pjc["epoca"] = a.epoca
        json.dump(pjc, open(pj_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        open(rbu_path, "wb").write(P.compilar(json.loads(json.dumps(pjc)))[0])
    gen = int(pjc.get("genero", 16)); epo = int(pjc.get("epoca", 4))
    inf.info(f"categoría: {CATEGORIAS[cat]}; género: {GENEROS[gen] if 0 <= gen < 20 else gen}; época: {EPOCAS[epo] if 0 <= epo < 5 else epo}; círculos: " + ", ".join(f"{CIRC_NOMBRES[k]} {td[i]}" for k, i in CIRC_IDX.items())
             + " (se cambia luego en el editor, panel Canción)")

    # 8. carpeta final + zip ---------------------------------------------------------------------------
    inf.paso("8. Paquete")
    final = os.path.join(work, "final", nombre)
    if os.path.exists(final):
        shutil.rmtree(final)
    os.makedirs(final)
    shutil.copy(TEMPLATE, final)
    import estrellas                                   # cortes de estrellas con NUESTRAS notas (no los de la plantilla)
    ev = estrellas.escribir(os.path.join(final, "BEATMATCH.STR.EDAT"), json.load(open(pj_path, encoding="utf-8")))
    inf.info(f"estrellas (Experto): 5★ {ev[3][6]:,} · oro {ev[3][7]:,} puntos")
    try:                                               # efectos de imagen: fuera los de la plantilla, dentro los del proyecto
        import efectos_juego
        fx = efectos_juego.escribir(os.path.join(final, "BEATMATCH.STR.EDAT"),
                                    json.load(open(pj_path, encoding="utf-8")).get("efectos", []))
        inf.info(f"efectos de imagen: {fx['eventos']} eventos (quitados {fx['quitados_plantilla']} de la plantilla)")
    except Exception as e:
        inf.aviso(f"no se pudieron escribir los efectos de imagen: {e}")
    shutil.copy(atm_path, final); shutil.copy(rbu_path, final)
    if prev_path:
        shutil.copy(prev_path, final)
    zpath = empaquetar(nombre, final)
    inf.info(f"carpeta: {final}")
    inf.info(f"{os.path.basename(PARA_DECK)}: {os.path.basename(zpath)} ({os.path.getsize(zpath) / 1e6:.0f} MB) — lo que hay "
             f"que copiar a la consola; cómo, en «{os.path.basename(PLUGIN_DIR)}/LÉEME»")
    if a.lab and os.path.isdir(os.path.join(ROOT, "lab")):          # solo en el PC de desarrollo
        dst = os.path.join(LAB_MUSIC, nombre)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(final, dst)
        inf.info(f"instalada en el laboratorio: {dst}")

    # limpieza: intermedios que ya no hacen falta (Demucs, decodificados, ATRAC3 estéreo). El editor solo usa
    # wav/, at3/<pista>.at3, final/ y proyecto.json. Una canción de 8 min dejaba ~1 GB (2026-11-24).
    if not a.conservar_intermedios:
        libre = 0
        for p in [os.path.join(work, x) for x in ("stems", "dec", "mezcla_para_demucs.wav", "preview_raw.oma")] \
                + [os.path.join(at3, k + "_lp2.at3") for k in ORDER]:
            if os.path.isdir(p):
                libre += sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs)
                shutil.rmtree(p, ignore_errors=True)
            elif os.path.isfile(p):
                libre += os.path.getsize(p); os.remove(p)
        if libre:
            inf.info(f"intermedios borrados ({libre / 1e6:.0f} MB; --conservar-intermedios para guardarlos)")

    # informe ------------------------------------------------------------------------------------------
    estado ="CON ERRORES" if (inf.errores or not ok) else ("LISTA, con avisos" if inf.avisos else "LISTA")
    cab = [f"# Importación: {rbu['title']} — {rbu['artist']}  [{nombre}]",
           f"Estado: {estado}   ({len(inf.avisos)} avisos, {len(inf.errores)} errores, {time.time() - t0:.0f} s)",
           f"Origen: {src}"]
    texto = "\n".join(cab + inf.lineas) + "\n"
    open(os.path.join(work, "INFORME.txt"), "w", encoding="utf-8").write(texto)
    json.dump({"nombre": nombre, "titulo": rbu["title"], "artista": rbu["artist"], "origen": src,
               "audio_s": audio_s, "estado": estado, "avisos": inf.avisos, "errores": inf.errores,
               "separado_con_demucs": separadas}, open(os.path.join(work, "importacion.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"\n{'=' * 60}\n{estado}: {nombre}  ->  {zpath}\nInforme: {os.path.join(work, 'INFORME.txt')}\n"
          "Para retocarla o pasarla a PPSSPP: «Abrir Rock Band Customs.bat»")
    return 1 if inf.errores else 0


if __name__ == "__main__":
    sys.exit(main())
