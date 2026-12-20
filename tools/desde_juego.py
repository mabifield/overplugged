"""DESDE EL JUEGO: trae al editor una canción YA COMPILADA para Rock Band Unplugged (la carpeta Z<NOMBRE> que va en
PSP/GAME/ULES01243/MUSIC, o el zip «Título - Artista.zip» de PARA LA DECK / RELEASES), p. ej. una custom que te pasó
un amigo o una tuya de la que ya no tienes el proyecto (usuario, 2026-12-09).

Una carpeta así lleva:  <N>.rbu (partitura)  <N>.ATM (5 pistas ATRAC3 cifradas)  BEATMATCH.STR.EDAT  <N>_PREVIEW.AT3
- .rbu -> proyecto.json (inverso de proyecto.compilar: tempo, compases, gemas, notas largas, estrella, solos, cabecera).
  Se comprueba recompilando: el .rbu sale byte a byte igual (si no, se avisa de cuántos bytes cambian).
- BEATMATCH -> efectos de imagen del proyecto (los que puso el editor: eventos que llaman a las funciones 36..52).
- .ATM -> wav/<pista>.wav (para ver la onda, oír y generar con el modelo). El .ATM, la vista previa y el BEATMATCH
  originales se quedan tal cual en final/: sin tocar nada en el editor, la canción sigue idéntica.
  Decodificar ATRAC3 necesita ffmpeg (tools/ffmpeg/ffmpeg.exe, el del PATH o C:/ffmpeg) o el paquete «av» (PyAV).

Uso:  python desde_juego.py <carpeta o zip> [--nombre ZNOMBRE] [--lab]      (importar.py lo llama solo)
      python desde_juego.py --probar <carpeta>     (solo des-compila, recompila y compara; no escribe nada)
"""
import os, sys, re, json, struct, shutil, zipfile, tempfile, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atm

ORDER_RBU = ["drums", "bass", "guitar", "vocals"]               # orden de pistas del .rbu
ORDER_ATM = ["drums", "bass", "guitar", "vocals", "fill"]       # orden de pistas del .ATM
SR = 44100
# RETARDO de atracdenc + decodificador: el audio decodificado sale 1163 muestras (26 ms) más tarde que el wav que se
# codificó (medido con clics, 2026-12-09: 1153..1170, mediana 1163, constante a lo largo de la canción). Se quita para
# que la onda del editor quede donde estaba el wav original (el que va a tiempo con las notas en el juego).
RETARDO = 1163
F_ESTRELLA, F_FIN_ESTRELLA = 0x02000000, 0x04000000


# ------------------------------------------------------------------------------------------ ¿es una canción del juego?
def _rbu_en(carpeta):
    """-> (nombre, ruta .rbu) si la carpeta tiene <N>.rbu y <N>.ATM; si no, None."""
    try:
        fs = os.listdir(carpeta)
    except OSError:
        return None
    low = {f.lower(): f for f in fs}
    for f in fs:
        if f.lower().endswith(".rbu"):
            n = f[:-4]
            if (n + ".atm").lower() in low:
                return n, os.path.join(carpeta, f)
    return None


def es_cancion_juego(src):
    """Carpeta Z<N> (o una que la contenga, p. ej. PSP/GAME/ULES01243/MUSIC/Z<N>) o zip con ella."""
    if os.path.isdir(src):
        if _rbu_en(src): return True
        return bool(_buscar_dentro(src))
    if os.path.isfile(src) and src.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(src) as z:
                ns = [x.lower() for x in z.namelist()]
        except Exception:
            return False
        return any(x.endswith(".rbu") and x[:-4] + ".atm" in ns for x in ns)
    return False


def _buscar_dentro(d, prof=5):
    for r, ds, fs in os.walk(d):
        if r[len(d):].count(os.sep) >= prof: ds[:] = []
        if _rbu_en(r): return r
    return None


def info(src):
    """-> (nombre de la carpeta del juego, título, artista) sin extraer nada (carpeta o zip); None si no es."""
    try:
        if os.path.isdir(src):
            car = src if _rbu_en(src) else _buscar_dentro(src)
            if not car: return None
            n, rbu = _rbu_en(car)
            h = open(rbu, "rb").read(100)
        else:
            with zipfile.ZipFile(src) as z:
                ns = z.namelist(); low = {x.lower() for x in ns}
                m = next((x for x in ns if x.lower().endswith(".rbu") and x.lower()[:-4] + ".atm" in low), None)
                if not m: return None
                n = os.path.basename(m)[:-4]
                with z.open(m) as f: h = f.read(100)
    except (OSError, zipfile.BadZipFile):
        return None
    t = lambda x: x.split(b"\0")[0].decode("utf-8", "replace")
    return n, t(h[4:52]), t(h[52:100])


def carpeta_de(src, destino_zips):
    """-> carpeta con <N>.rbu + <N>.ATM (un zip se extrae en destino_zips/<nombre del zip>)."""
    if os.path.isdir(src):
        return src if _rbu_en(src) else _buscar_dentro(src)
    dst = os.path.join(destino_zips, os.path.splitext(os.path.basename(src))[0])
    if not (os.path.isdir(dst) and _buscar_dentro(dst)):
        shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
        with zipfile.ZipFile(src) as z:
            for m in z.infolist():                     # solo lo de la canción, y sin salirse de la carpeta
                p = os.path.normpath(m.filename)
                if m.is_dir() or p.startswith("..") or os.path.isabs(p): continue
                if not re.search(r"\.(rbu|atm|edat|at3)$", p, re.I): continue
                out = os.path.join(dst, p); os.makedirs(os.path.dirname(out), exist_ok=True)
                with z.open(m) as a, open(out, "wb") as b: shutil.copyfileobj(a, b)
    return _buscar_dentro(dst)


# ------------------------------------------------------------------------------------------ .rbu -> proyecto
def _bpm_de(us, ms_sig, ms_aqui, dticks):
    """B (bpm*1000, entero) que da exactamente ese µs por negra; si hay varios (tempos muy rápidos), el que mejor
    reproduce los ms del cambio de tempo siguiente."""
    c = int(round(60_000_000_000 / us))
    cands = [b for b in range(c - 3, c + 4) if b > 0 and int(round(60_000_000_000 / b)) == us] or [c]
    if ms_sig is None or len(cands) == 1:
        return cands[0]
    return min(cands, key=lambda b: abs(ms_aqui + dticks / 480 * 60000.0 / (b / 1000.0) - ms_sig))


def decompilar(data):
    """bytes del .rbu -> proyecto (dict) en el formato de proyecto.py."""
    b = data; off = 244

    def u32():
        nonlocal off
        v = struct.unpack_from("<I", b, off)[0]; off += 4; return v
    ver = struct.unpack_from("<i", b, 0)[0]
    if ver != 2: raise ValueError(f"versión de .rbu desconocida ({ver})")
    txt = lambda s: s.split(b"\0")[0].decode("utf-8", "replace")
    titulo, artista = txt(b[4:52]), txt(b[52:100])
    banda, genero, epoca, inicial, tdb = struct.unpack_from("<4iI", b, 100)
    td = [(tdb >> (4 * i)) & 15 for i in range(5)]
    fin_tick, magia = struct.unpack_from("<2I", b, 120)
    n = u32(); tempo = [struct.unpack_from("<fiI", b, off + 12 * i) for i in range(n)]; off += 12 * n
    n = u32(); beats = [struct.unpack_from("<2i", b, off + 8 * i) for i in range(n)]; off += 8 * n
    n = u32(); meas = [struct.unpack_from("<4i", b, off + 16 * i) for i in range(n)]; off += 16 * n
    sync = []
    for mi, num, den, t in meas:
        sync.append(f"{t} = TS {num} {den.bit_length() - 1}")
    for i, (ms, t, us) in enumerate(tempo):
        sig = tempo[i + 1] if i + 1 < len(tempo) else None
        bpm = _bpm_de(us, sig[0] if sig else None, ms, (sig[1] - t) if sig else 0)
        sync.append(f"{t} = B {bpm}")
    # final del mapa de compases = final del último compás
    if meas and beats:
        num, den, t_ult = meas[-1][1], meas[-1][2], meas[-1][3]
        bl = 480 * 4 // den
        ult = beats[-1][0]
        k = (ult - t_ult) // (bl * num)                     # compases enteros desde el último cambio de compás
        end_tick = t_ult + (k + 1) * bl * num
    else:
        end_tick = 0
    niveles = []
    for lv in range(4):
        ln = u32(); fin = off + ln
        gems = []
        for _ in range(4):
            n = u32(); gems.append([struct.unpack_from("<fIHHHBBI", b, off + 20 * i) for i in range(n)]); off += 20 * n
        for _ in range(4):
            n = u32(); off += 16 * n
        solos = []
        for _ in range(4):
            n = u32(); solos.append([struct.unpack_from("<ffiii", b, off + 20 * i) for i in range(n)]); off += 20 * n
        if off != fin: raise ValueError(f"nivel {lv}: tamaño incoherente en el .rbu")
        nv = {}
        for k, inst in enumerate(ORDER_RBU):
            g = gems[k]
            gemas = [{"t": r[1], "lanes": r[5] & 15, "len": (r[4] if not (r[6] & 0x02) else 0)} for r in g]
            estrella, a = [], None
            for r in g:
                if r[7] & F_ESTRELLA:
                    if a is None: a = r[1]
                    if r[7] & F_FIN_ESTRELLA: estrella.append([a, r[1]]); a = None
                elif a is not None:                         # frase sin marca de fin (no debería pasar)
                    estrella.append([a, prev]); a = None
                prev = r[1]
            if a is not None: estrella.append([a, g[-1][1]])
            nv[inst] = {"gemas": gemas, "estrella": estrella, "solos": [[s[2], s[2] + s[3]] for s in solos[k]]}
        niveles.append(nv)
    if off != len(b): raise ValueError("bytes sobrantes al final del .rbu")
    # pistas de RELLENO (1 nota roja al final, la pone proyecto.validar en las vacías): se quitan, la compilación las repone
    todas = [x for nv in niveles for k in ORDER_RBU for x in nv[k]["gemas"]]
    for nv in niveles:
        for k in ORDER_RBU:
            g = nv[k]["gemas"]
            if len(g) == 1 and g[0]["lanes"] == 1 and not g[0]["len"] and not nv[k]["estrella"]:
                otras = [x["t"] + x["len"] for x in todas if x is not g[0]]
                if not otras or g[0]["t"] >= max(otras):
                    nv[k]["gemas"] = []
    return {"formato": "juego", "res": 480, "sync": sync, "end_tick": end_tick, "titulo": titulo, "artista": artista,
            "banda": banda, "genero": genero, "epoca": epoca, "inicial": inicial, "dificultades": td, "niveles": niveles,
            "version": 1, "instrumentos": ORDER_RBU,
            **({"fin_audio_tick": fin_tick} if magia == 0x314E4946 else {})}


def comparar(original, pj):
    """Recompila el proyecto y lo compara con el .rbu original. -> (resumen en texto, iguales_byte_a_byte)
    Lo normal si no sale idéntico: ms con redondeo distinto (la canción vino de una resolución que no es 480) o notas
    largas que el compilador de ahora recorta (hueco antes de la siguiente)."""
    import proyecto as P
    nuevo, avisos, _ = P.compilar(json.loads(json.dumps(pj)))
    if nuevo == original: return "recompilada sale IGUAL byte a byte", True
    a, b = _gemas(original), _gemas(nuevo)
    if len(a) != len(b): return f"OJO: recompilada cambia el número de notas ({len(a)} -> {len(b)})", False
    ms = max([abs(x[0] - y[0]) for x, y in zip(a, b)] + [0.0])
    otras = sum(1 for x, y in zip(a, b) if (x[1], x[5], x[7] & 0xFFFF0000) != (y[1], y[5], y[7] & 0xFFFF0000))
    colas = sum(1 for x, y in zip(a, b) if x[4] != y[4])
    t = f"recompilada: mismas notas (diferencia de tiempo máx. {ms:.3f} ms)"
    if colas: t += f"; {colas} notas largas quedan algo más cortas (hueco antes de la siguiente, regla actual)"
    if otras: t += f"; OJO: {otras} notas cambian de posición, botón o marca"
    return t, False


def _gemas(b):
    """Todas las gemas del .rbu (4 niveles x 4 pistas, en orden) como tuplas (ms, tick, dur_ms, dur_ms2, dur_t, carriles,
    byte F, marcas)."""
    out = []; off = 244
    for k in range(3):                                      # tempo, pulsos, compases
        n = struct.unpack_from("<I", b, off)[0]; off += 4 + n * (12, 8, 16)[k]
    for lv in range(4):
        ln = struct.unpack_from("<I", b, off)[0]; off += 4; fin = off + ln
        for t in range(4):
            n = struct.unpack_from("<I", b, off)[0]; off += 4
            out += [struct.unpack_from("<fIHHHBBI", b, off + 20 * i) for i in range(n)]
            off += 20 * n
        off = fin
    return out


# ------------------------------------------------------------------------------------------ efectos del BEATMATCH
def leer_efectos(beatmatch, crudos=False):
    """Efectos de imagen puestos con el editor (Experto) -> [{t0, t1, tipo}] en ticks de 480. Los de la plantilla
    (ajustes con argumentos) no son efectos del proyecto y no salen."""
    import efectos_juego as E
    b = open(beatmatch, "rb").read()
    s, e = E.bloques(b)[-1]
    blk = b[s:e]
    A = E.analizar(blk)
    nombre = {}
    for k, v in E.TIPOS.items():
        nombre.setdefault(v, k)                              # el primero del catálogo (fxNN), no los nombres antiguos
    ev = []
    for r in A["regs"]:
        i = r["id"] & 0xffff
        if r["estado"] != 5 or i >= A["n"]: continue
        o = A["entradas"][i]
        w = struct.unpack_from("<3I", blk, o)
        if w[0] == 0x00310101 and (w[1] & 0xffff) == 0x0116 and w[2] == 0xff:   # script de una sola llamada (los nuestros)
            v = w[1] >> 16
            if v == E.APAGADO or v in nombre: ev.append((r["tick"], v))
    ev.sort()
    out, abierto = [], None
    for t, v in ev:
        if abierto: out.append({"t0": int(abierto[0]), "t1": int(t), "tipo": nombre[abierto[1]]}); abierto = None
        if v != E.APAGADO: abierto = (t, v)
    if abierto: out.append({"t0": int(abierto[0]), "t1": int(abierto[0]) + 1920, "tipo": nombre[abierto[1]]})
    # la plantilla (Constant Motion) trae uno así (fx45 en 260280); las customs anteriores a los efectos lo conservan.
    # No es del proyecto: fuera (al guardar, efectos_juego lo quita igualmente)
    if crudos: return out
    pl = os.path.join(HERE, "plantilla", "BEATMATCH.STR.EDAT")
    de_plantilla = list(DE_PLANTILLA)
    if os.path.exists(pl):
        try: de_plantilla += [tuple(x.values()) for x in leer_efectos(pl, crudos=True)]
        except Exception: pass
    return [x for x in out if tuple(x.values()) not in de_plantilla]


DE_PLANTILLA = [(260280, 262200, "fx45")]


# ------------------------------------------------------------------------------------------ audio
def _ffmpeg():
    for f in (os.path.join(HERE, "ffmpeg", "ffmpeg.exe"), shutil.which("ffmpeg"), r"C:\ffmpeg\bin\ffmpeg.exe"):
        if f and os.path.exists(f): return f
    return None


def puede_decodificar():
    if _ffmpeg(): return True
    try:
        import av  # noqa: F401
        return True
    except ImportError:
        return False


def _decodificar(path_at3):
    """ATRAC3 mono (RIFF) -> float32 mono a 44100 Hz."""
    import numpy as np
    ff = _ffmpeg()
    if ff:
        r = subprocess.run([ff, "-v", "error", "-i", path_at3, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                           capture_output=True, check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return np.frombuffer(r.stdout, np.float32).copy()
    import av
    partes = []
    with av.open(path_at3) as c:
        rs = av.AudioResampler(format="flt", layout="mono", rate=SR)
        for fr in c.decode(audio=0):
            for x in rs.resample(fr): partes.append(x.to_ndarray().reshape(-1))
        for x in rs.resample(None): partes.append(x.to_ndarray().reshape(-1))
    return np.concatenate(partes).astype(np.float32)


def audio_a_wav(atm_path, wavdir, informar=print):
    """.ATM -> wavdir/<pista>.wav (mono, 16 bits, 44100 Hz, todas de igual longitud). -> segundos."""
    import numpy as np, soundfile as sf
    b = open(atm_path, "rb").read(); h = atm.parse_header(b)
    encs, _ = atm.deinterleave(b, h)
    tmp = tempfile.mkdtemp(prefix="rbu_juego_")
    try:
        ys = {}
        for t in range(h["num"]):
            f = os.path.join(tmp, f"{t}.at3")
            open(f, "wb").write(atm.track_plain(encs[t], h, t))
            ys[ORDER_ATM[t] if t < len(ORDER_ATM) else f"pista{t}"] = _decodificar(f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ys = {k: v[RETARDO:] for k, v in ys.items()}
    n = max(len(y) for y in ys.values()) + RETARDO
    n = (n + 1023) // 1024 * 1024                     # como escribir_pistas: múltiplo de 1024 muestras
    os.makedirs(wavdir, exist_ok=True)
    for k in ORDER_ATM:
        y = np.zeros(n, np.float32); v = ys.get(k)
        if v is not None: y[:len(v)] = v
        sf.write(os.path.join(wavdir, k + ".wav"), np.clip(y, -1, 1), SR, subtype="PCM_16")
    return n / SR


# ------------------------------------------------------------------------------------------ importar
def importar(src, nombre, work, lab_music=None, informar=print, origen=None):
    """Crea el proyecto del editor en `work` a partir de la carpeta/zip del juego. -> dict con el resumen."""
    car = carpeta_de(src, os.path.join(os.path.dirname(work), "Canciones", "_convertidas")) if not os.path.isdir(src) or not _rbu_en(src) else src
    if not car: raise ValueError("no encuentro dentro el .rbu y el .ATM de la canción")
    n_orig, rbu_path = _rbu_en(car)
    fs = {f.lower(): os.path.join(car, f) for f in os.listdir(car)}
    atm_path = fs[(n_orig + ".atm").lower()]
    bm_path = fs.get("beatmatch.str.edat") or fs.get("beatmatch.str")
    prev_path = fs.get((n_orig + "_preview.at3").lower())
    original = open(rbu_path, "rb").read()
    pj = decompilar(original)
    texto, iguales = comparar(original, pj)
    informar(f"«{pj['titulo']}» de {pj['artista']} (carpeta del juego {n_orig})")
    informar("partitura: " + texto)
    cuenta = [len(pj["niveles"][3][k]["gemas"]) for k in ORDER_RBU]
    informar("Experto: " + ", ".join(f"{k} {c}" for k, c in zip(("batería", "bajo", "guitarra", "voz"), cuenta)))
    efectos = []
    if bm_path:
        try:
            efectos = leer_efectos(bm_path)
            if efectos: informar(f"efectos de imagen: {len(efectos)}")
        except Exception as e:
            informar(f"AVISO: no pude leer los efectos de imagen ({e}); al guardar en el editor se quitarían")
    if efectos: pj["efectos"] = efectos
    if "fin_audio_tick" not in pj:                     # hecha antes del 09/12: se le pone el fin del audio (sin parón)
        import proyecto as P
        if P.poner_fin_audio(pj, atm_path):
            original = P.compilar(json.loads(json.dumps(pj)))[0]
            informar("añadido el fin del audio a la partitura (quita el parón de 0,5 s al final con rbcustoms 0.7)")
    pj["origen"] = os.path.abspath(origen or src)
    pj["volumen_db"] = 0
    if not puede_decodificar():
        raise RuntimeError("para traer el audio de una canción del juego hace falta ffmpeg (pon ffmpeg.exe en "
                           "tools\\ffmpeg) o el paquete «av»")
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work)
    t0 = time.time()
    audio_s = audio_a_wav(atm_path, os.path.join(work, "wav"), informar)
    informar(f"audio: 5 pistas de {audio_s:.1f} s ({time.time() - t0:.0f} s)")
    # el .rbu de la carpeta lleva el nombre nuevo (el juego busca <carpeta>/<carpeta>.rbu)
    final = os.path.join(work, "final", nombre); os.makedirs(final)
    shutil.copy(atm_path, os.path.join(work, nombre + ".ATM")); shutil.copy(atm_path, os.path.join(final, nombre + ".ATM"))
    open(os.path.join(work, nombre + ".rbu"), "wb").write(original)
    open(os.path.join(final, nombre + ".rbu"), "wb").write(original)
    if bm_path: shutil.copy(bm_path, os.path.join(final, "BEATMATCH.STR.EDAT"))
    if prev_path:
        shutil.copy(prev_path, os.path.join(work, nombre + "_PREVIEW.AT3"))
        shutil.copy(prev_path, os.path.join(final, nombre + "_PREVIEW.AT3"))
    json.dump(pj, open(os.path.join(work, "proyecto.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(work, "volumen_aplicado.txt"), "w").write("0.00")
    if lab_music and os.path.isdir(os.path.dirname(lab_music)):
        dst = os.path.join(lab_music, nombre)
        shutil.rmtree(dst, ignore_errors=True); shutil.copytree(final, dst)
    return {"pj": pj, "audio_s": audio_s, "final": final, "iguales": iguales, "efectos": len(efectos),
            "sin_beatmatch": not bm_path, "sin_preview": not prev_path, "nombre_original": n_orig}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) >= 3 and sys.argv[1] == "--probar":
        car = carpeta_de(sys.argv[2], tempfile.mkdtemp())
        n, r = _rbu_en(car)
        data = open(r, "rb").read(); pj = decompilar(data)
        print(n, pj["titulo"], "-", pj["artista"], "|", comparar(data, pj)[0])
        bm = os.path.join(car, "BEATMATCH.STR.EDAT")
        if os.path.exists(bm): print("efectos:", leer_efectos(bm))
    else:
        print(__doc__)
