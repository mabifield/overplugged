"""De audio (pistas separadas) a PROYECTO del editor, con los modelos de transcriptor.py.

  1. rasgos: cada pista a 24 kHz mono -> mel 96 (+ semitonos 72 en bajo/guitarra/voz), 100 cuadros/s (como oficiales.py)
  2. pulsos: modelo «pulsos» sobre la mezcla -> tempo global (autocorrelación) -> programación dinámica (Ellis)
     -> pulsos suavizados -> primer pulso de compás (4/4) -> mapa de tempo («sync» con un tempo por pulso)
  3. notas: modelo de cada instrumento -> picos -> carriles / notas largas -> ticks: batería, bajo y guitarra a la
     rejilla de semicorcheas (o tresillo si encaja claramente mejor); la voz sin rejilla (como en los oficiales)
  4. estrella: frases como las de Harmonix (una cada ~9 compases, ~3/4 de compás; voz cada ~14)
  5. proyecto: mismo formato que chart2rbu/rbmid2rbu -> proyecto.compilar() da el .rbu

Uso de prueba: venv-ai\\Scripts\\python.exe transcribir.py <carpeta con drums.wav bass.wav guitar.wav vocals.wav [mezcla.wav]> <proyecto.json>
"""
import os, sys, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oficiales as O
import transcriptor as T

INSTR = ["drums", "bass", "guitar", "vocals"]


# ------------------------------------------------------------------------------------------ 1. rasgos
def a_24k(y, sr):
    from scipy.signal import resample_poly
    y = np.asarray(y, np.float32)
    if y.ndim == 2: y = y.mean(1)
    if sr == O.SR: return y
    g = math.gcd(int(sr), O.SR)
    return resample_poly(y, O.SR // g, int(sr) // g).astype(np.float32)


def rasgos(pistas, sr):
    """pistas: {drums,bass,guitar,vocals,(mix)} -> entradas de cada modelo (nin, T), mismo T para todas."""
    ys = {k: a_24k(v, sr) for k, v in pistas.items()}
    if "mix" not in ys:
        n = max(len(v) for v in ys.values()); m = np.zeros(n, np.float32)
        for v in ys.values(): m[:len(v)] += v
        ys["mix"] = m
    n = max(len(v) for v in ys.values())
    ys = {k: np.pad(v, (0, n - len(v))) for k, v in ys.items()}
    X = {}
    for k in INSTR:
        x = O.mel(ys[k]).astype(np.float32)
        if k in T.CON_TONO: x = np.concatenate([x, O.tono(ys[k]).astype(np.float32)], 0)
        X[k] = x
    X["pulsos"] = O.mel(ys["mix"]).astype(np.float32)
    return X


# ------------------------------------------------------------------------------------------ 2. pulsos y tempo
def tempo_global(act, lo=35, hi=140):
    a = act - act.mean()
    n = 1 << int(np.ceil(np.log2(2 * len(a))))
    F = np.fft.rfft(a, n); ac = np.fft.irfft(F * np.conj(F), n)[:hi + 2]
    lags = np.arange(lo, hi + 1)
    w = np.exp(-0.5 * (np.log2(lags / 50.0) / 0.9) ** 2)      # preferencia suave por ~120 bpm
    s = ac[lo:hi + 1] * w
    k = int(np.argmax(s)); L = lags[k]
    if 0 < k < len(s) - 1:                                     # refinado parabólico
        y0, y1, y2 = s[k - 1], s[k], s[k + 1]; d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-12)
        L = L + float(np.clip(d, -0.5, 0.5))
    return float(L)


def seguir_pulsos(act, periodo, alfa=8.0):
    """programación dinámica: pulsos donde la activación es alta y separados ~periodo (±25 %)."""
    T_ = len(act); C = act.astype(np.float64).copy(); prev = np.full(T_, -1)
    lo, hi = int(round(periodo * 0.75)), int(round(periodo * 1.33))
    taus = np.arange(lo, hi + 1); pen = -alfa * np.log(taus / periodo) ** 2
    for t in range(lo, T_):
        cand = C[t - taus] + pen
        j = int(np.argmax(cand))
        if cand[j] > 0:
            C[t] = act[t] + cand[j]; prev[t] = t - taus[j]
    # final: el mejor en el último periodo
    t = int(np.argmax(C[max(0, T_ - hi):])) + max(0, T_ - hi)
    b = [t]
    while prev[b[-1]] >= 0: b.append(int(prev[b[-1]]))
    b = np.array(b[::-1], float)
    # precisión por debajo del cuadro (parábola) y suavizado local (pulso de batería humano: ±10 ms)
    for i, f in enumerate(b.astype(int)):
        if 0 < f < T_ - 1:
            y0, y1, y2 = act[f - 1], act[f], act[f + 1]; den = y0 - 2 * y1 + y2
            if den < 0: b[i] = f + float(np.clip(0.5 * (y0 - y2) / den, -0.5, 0.5))
    return suavizar(b)


def suavizar(b, w=4):
    out = b.copy()
    for i in range(len(b)):
        a, c = max(0, i - w), min(len(b), i + w + 1)
        x = np.arange(a, c); A = np.polyfit(x, b[a:c], 1)
        out[i] = np.polyval(A, i)
    return out


def rellenar_pulsos(b, fin):
    """extiende los pulsos hacia atrás hasta el principio y hacia delante hasta fin (cuadros)."""
    b = list(b)
    p0 = b[1] - b[0] if len(b) > 1 else 50
    while b[0] - p0 > 0: b.insert(0, b[0] - p0)
    p1 = b[-1] - b[-2] if len(b) > 1 else 50
    while b[-1] + p1 < fin: b.append(b[-1] + p1)
    return np.array(b)


METODOS_REJILLA = ("actual", "suave", "fase", "fino")


def _act_en(act, b):
    return np.interp(b, np.arange(len(act)), act)


def suavizar_robusto(b, w=16, it=3, tol=4.0):
    """recta local (±w pulsos) con los pulsos que se salen más de tol cuadros apartados: el tempo de una grabación
    de estudio apenas cambia de un pulso a otro; el seguidor de pulsos sí (se va a los golpes cercanos)."""
    out = b.copy(); n = len(b)
    for i in range(n):
        a, c = max(0, i - w), min(n, i + w + 1)
        x = np.arange(a, c, dtype=float); yv = b[a:c]; m = np.ones(len(x), bool)
        for _ in range(it):
            A = np.polyfit(x[m], yv[m], 1); r = np.abs(np.polyval(A, x) - yv)
            m2 = r <= max(tol, np.percentile(r, 70))
            if m2.sum() < 4 or (m2 == m).all(): break
            m = m2
        out[i] = np.polyval(A, i)
    return out


def corregir_media_fase(b, act):
    """si los puntos medios entre pulsos tienen más activación que los pulsos, la rejilla va a contratiempo."""
    mid = (b[:-1] + b[1:]) / 2
    if _act_en(act, mid).mean() > 1.15 * _act_en(act, b).mean():
        p = b[1] - b[0]
        return np.concatenate([[mid[0] - p], mid]) if mid[0] - p > 0 else mid
    return b


def afinar(b, act, rango=4, w=8):
    """desplazamiento fino por tramos de w pulsos (±rango cuadros) hacia donde la activación es máxima, suavizado."""
    sm = np.convolve(act, np.ones(3) / 3, "same")
    offs = []
    for i in range(len(b)):
        a, c = max(0, i - w // 2), min(len(b), i + w // 2 + 1)
        sc = [_act_en(sm, b[a:c] + o).sum() for o in np.arange(-rango, rango + 0.01, 0.5)]
        offs.append(np.arange(-rango, rango + 0.01, 0.5)[int(np.argmax(sc))])
    offs = np.convolve(np.pad(offs, 4, mode="edge"), np.ones(9) / 9, "valid")
    return b + offs


MEDIOS_DOBLE = 0.5      # activación de pulso entre pulsos / en los pulsos a partir de la cual el tempo va a la mitad
BPM_MAX = 240


def doble_por_medios(act, b):
    """¿Tempo detectado a la mitad? Si entre cada dos pulsos hay casi tanta activación de «pulso» como en ellos, esos
    puntos medios también son pulsos. 12 oficiales reservadas + ROSE: a la mitad 0,56 / 0,59 / 0,85; bien <= 0,42."""
    b = b[(b > 0) & (b < len(act) - 1)]
    if len(b) < 8: return False
    mid = (b[:-1] + b[1:]) / 2
    return _act_en(act, mid).mean() >= MEDIOS_DOBLE * _act_en(act, b).mean()


def mapa_de_pulsos(P, T_, bpm_aprox=None, metodo="actual"):   # suave/fase/fino no mejoran (evaluar_rejilla.py)
    """bpm_aprox: si el usuario sabe el tempo, se corrige el detectado al doble/mitad más cercano (86 -> 172...)."""
    act = P[0]
    periodo = tempo_global(act)
    b = seguir_pulsos(act, periodo)
    if not bpm_aprox and doble_por_medios(act, b) and 6000.0 / periodo * 2 <= BPM_MAX:
        bpm_aprox = 2 * 6000.0 / periodo                          # tempo detectado a la mitad: se dobla solo
    if bpm_aprox:
        k = int(round(np.log2(bpm_aprox / (6000.0 / periodo))))
        for _ in range(max(0, k)):                               # doble: un pulso nuevo a mitad de cada par
            b = np.sort(np.concatenate([b, (b[:-1] + b[1:]) / 2])); periodo /= 2
        for _ in range(max(0, -k)):                              # mitad: uno de cada dos (el par más fuerte)
            idx = np.clip(np.round(b).astype(int), 0, T_ - 1)
            par = int(act[idx[1::2]].mean() > act[idx[0::2]].mean())
            b = b[par::2]; periodo *= 2
    if metodo != "actual":
        b = suavizar_robusto(b)
        if metodo in ("fase", "fino"): b = corregir_media_fase(b, act)
        if metodo == "fino": b = afinar(b, act)
    b = rellenar_pulsos(b, T_ + 400)
    # primer pulso del compás: la fase (0..3) donde la activación de «compás» es más alta
    idx = np.clip(np.round(b).astype(int), 0, T_ - 1)
    fase = int(np.argmax([P[1][idx[k::4]].mean() for k in range(4)]))
    return b * 10.0, fase, 6000.0 / periodo                    # ms de cada pulso, fase, bpm


class Rejilla:
    """ms <-> tick con los pulsos detectados (480 ticks por pulso; el primer compás entero empieza en tick múltiplo de 1920)."""
    def __init__(self, pulsos_ms, fase):
        b = list(pulsos_ms)
        # tick del pulso 0: que los pulsos de compás (fase, fase+4, …) caigan en múltiplos de 1920; el tramo
        # [0, pulso 0] lleva j pulsos de antecompás (1..4) para que el tick 0 sea el ms 0
        j = (4 - fase) % 4 or 4
        self.ms = np.array([0.0] + b); self.tk = np.array([0] + [480 * (j + i) for i in range(len(b))], float)
        self.j = j

    def tick(self, ms):
        return float(np.interp(ms, self.ms, self.tk, right=self.tk[-1] + (ms - self.ms[-1]) * 480 / (self.ms[-1] - self.ms[-2])))

    def ms_de(self, tk):
        return float(np.interp(tk, self.tk, self.ms))

    def sync(self):
        out = ["0 = TS 4 2"]
        for i in range(len(self.ms) - 1):
            dms = self.ms[i + 1] - self.ms[i]; dtk = self.tk[i + 1] - self.tk[i]
            bpm = 60000.0 / (dms * 480 / dtk)
            out.append(f"{int(self.tk[i])} = B {int(round(bpm * 1000))}")
        return out


# ------------------------------------------------------------------------------------------ 3. notas
def a_rejilla(tk, inst):
    if inst == "vocals": return int(round(tk))
    base = math.floor(tk / 480) * 480; r = tk - base
    s16 = round(r / 120) * 120; s3 = round(r / 160) * 160
    # tresillo solo si encaja claramente mejor (en los oficiales son ~3 %)
    q = s3 if abs(r - s3) + 25 < abs(r - s16) else s16
    return int(base + q)


AJUSTE_MAX_MS = 20      # una nota solo se lleva a la rejilla si queda a menos de esto de donde suena


def notas_instrumento(P, inst, d, rj, umbral=None):
    out = {}
    maxc = 1 if d <= 1 and inst in ("bass", "vocals") else 2
    for f, ln, dur in T.notas(P, inst, d, umbral, max_carriles=maxc):
        ms = f * 10.0
        t = a_rejilla(rj.tick(ms), inst)
        if abs(rj.ms_de(t) - ms) > AJUSTE_MAX_MS:              # la rejilla está lejos de lo que suena: manda el audio
            t = int(round(rj.tick(ms)))
        if t in out:                                              # dos golpes al mismo tick: acorde (máx. 2)
            l = out[t]["lanes"] | ln
            while bin(l).count("1") > 2: l &= l - 1
            out[t]["lanes"] = l; continue
        ln_t = 0
        if dur:
            fin = a_rejilla(rj.tick(ms + dur * 10.0), inst)
            ln_t = fin - t if fin - t >= 240 else 0
        out[t] = {"t": t, "lanes": ln, "len": ln_t}
    g = [out[t] for t in sorted(out)]
    # separación mínima por dificultad (como las reducciones oficiales): Fácil >= 1/8, Medio >= 1/8 con tresillos
    gap = {0: 240, 1: 160, 2: 120, 3: 60}[d] if inst != "vocals" else {0: 200, 1: 120, 2: 60, 3: 30}[d]
    res = []
    for x in g:
        if res and x["t"] - res[-1]["t"] < gap: continue
        res.append(x)
    return res


# ------------------------------------------------------------------------------------------ 4. estrella
def frases_estrella(gemas, cada, largo=1440):
    """[[a, b]] en ticks: una frase cada `cada` compases, desde el compás 4, con las notas de ~3/4 de compás."""
    if not gemas: return []
    ts = [g["t"] for g in gemas]; out = []
    m = 4
    fin = ts[-1] // 1920
    while m <= fin:
        a0 = m * 1920
        i = np.searchsorted(ts, a0)
        if i < len(ts) and ts[i] < a0 + 1920 * 2:                 # primera nota a partir de este compás
            a = ts[i]; j = np.searchsorted(ts, a + largo) - 1
            if j - i >= 1:
                out.append([a, ts[j]]); m = ts[j] // 1920 + cada; continue
        m += 1
    return out


MUDA_DB = -60      # nota donde la pista no suena -> fantasma (p. ej. el paso del ruido de fondo de Demucs al silencio
                   # digital del final: el bajo de TODAS las importadas acababa con una nota verde suelta, 2026-11-25).
                   # Oficiales (12 reservadas, Experto): 2 de 36.884 notas por debajo de -60 dB (batería), 0 en el resto.


def quitar_mudas(g, y, sr, ms_de, umbral=MUDA_DB):
    """Quita las notas cuyo audio de la pista (max de [-30, +120] y [+40, +250] ms) está por debajo de `umbral` dBFS."""
    y = np.asarray(y, np.float32)
    if y.ndim == 2: y = y.mean(1)
    if not len(g) or not len(y): return g
    cs = np.concatenate([[0.0], np.cumsum(y.astype(np.float64) ** 2)])
    def db(a_ms, b_ms):
        a = int(np.clip(a_ms * sr / 1000, 0, len(y) - 1)); b = int(np.clip(b_ms * sr / 1000, a + 1, len(y)))
        return 10 * np.log10((cs[b] - cs[a]) / (b - a) + 1e-18)
    out = []
    for x in g:
        m = ms_de(x["t"])
        if max(db(m - 30, m + 120), db(m + 40, m + 250)) >= umbral: out.append(x)
    return out


# ------------------------------------------------------------------------------------------ 5. proyecto
def transcribir(pistas, sr, titulo, artista, informe=print, umbrales=None, bpm_aprox=None, detalle=None):
    """detalle {inst: factor}: multiplica los umbrales de ese instrumento (barra «Más completa» del importador)."""
    X = rasgos(pistas, sr)
    T_ = X["pulsos"].shape[1]
    informe(f"rasgos: {T_ / 100:.1f} s")
    Pp = T.predecir("pulsos", X["pulsos"])
    pulsos_ms, fase, bpm = mapa_de_pulsos(Pp, T_, bpm_aprox)
    rj = Rejilla(pulsos_ms, fase)
    informe(f"tempo: ~{bpm:.1f} bpm, {len(pulsos_ms)} pulsos (uno por pulso en el mapa de tempo)")
    niveles = [{} for _ in range(4)]
    resumen = []
    for inst in INSTR:
        P = T.predecir(inst, X[inst])
        u = (umbrales or {}).get(inst) or T.UMBRAL[inst]
        u = [x * float((detalle or {}).get(inst, 1.0)) for x in u]
        cuenta = []
        for d in range(4):
            g = quitar_mudas(notas_instrumento(P, inst, d, rj, u[d]), pistas[inst], sr, rj.ms_de)
            if not g:                                               # REGLA: ninguna pista vacía
                g = [{"t": int(rj.tick(T_ * 10.0 - 6000)), "lanes": 1, "len": 0}]
            niveles[d][inst] = {"gemas": g, "estrella": [], "solos": []}
        import variedad                                     # colores por tono si sale plano + acordes donde suena fuerte
        variedad.enriquecer({"niveles": niveles}, inst, pistas[inst], sr, rj.ms_de, informe)
        for d in range(4):
            cuenta.append(len(niveles[d][inst]["gemas"]))
        # estrella: las mismas frases (por tiempo) en todas las dificultades, sacadas de Experto
        sp = frases_estrella(niveles[3][inst]["gemas"], 14 if inst == "vocals" else 9)
        for d in range(4):
            ts = [x["t"] for x in niveles[d][inst]["gemas"]]
            niveles[d][inst]["estrella"] = [[a, b] for a, b in sp
                                           if any(a <= t <= b for t in ts)]
        resumen.append(f"{inst} " + "/".join(map(str, cuenta)) + f" (estrella {len(sp)})")
    informe("notas Fácil/Medio/Difícil/Experto: " + ", ".join(resumen))
    last = max(g["t"] + g["len"] for nv in niveles for k in INSTR for g in nv[k]["gemas"])
    end_tick = (last // 1920 + 3) * 1920
    pj = {"origen": "", "formato": "audio", "res": 480, "sync": rj.sync(), "end_tick": int(end_tick),
            "titulo": titulo, "artista": artista, "banda": 3, "genero": 16, "epoca": 4, "inicial": 2,
            "dificultades": [3, 3, 3, 3, 3], "niveles": niveles, "version": 1, "instrumentos": INSTR,
            "transcripcion": {"bpm": round(bpm, 2), "fase": fase, "antecompas": rj.j}}
    import completar                                     # reglas de jugabilidad (manos, batería, límites de Trooper)
    for inst in INSTR:
        completar.aplicar_reglas(pj, inst)
    return pj


def evaluar_pulsos():
    """canciones reservadas: pulsos detectados vs mapa de tempo oficial (acierto = a menos de 70 ms)."""
    tr, va = T.reparto(T.lista_canciones())
    res = []
    for n in va:
        c = T.Cancion(n, "pulsos")
        P = T.predecir("pulsos", c.X.astype(np.float32))
        b_ms, fase, bpm = mapa_de_pulsos(P, c.T)
        ref = np.where(c.Y[0] >= 1)[0] * 10.0
        refc = np.where(c.Y[1] >= 1)[0] * 10.0
        a0, a1 = ref[0] - 100, ref[-1] + 100
        det = b_ms[(b_ms >= a0) & (b_ms <= a1)]
        hit = lambda x, y: np.mean([np.min(np.abs(y - v)) <= 70 for v in x]) if len(x) and len(y) else 0
        p, r = hit(det, ref), hit(ref, det)
        f1 = 2 * p * r / max(1e-9, p + r)
        # compases: los pulsos detectados en fase (j-ésimo de cada 4) que caen en un primer pulso oficial
        bar = det[[i for i in range(len(det)) if (i - (fase - int(np.searchsorted(b_ms, a0)))) % 4 == 0]]
        pc = hit(bar, refc)
        bpm_ref = 60000 / np.median(np.diff(ref))
        res.append((f1, pc))
        print(f"  {n:22s} pulsos F1 {f1:.0%}  compás bien {pc:.0%}  bpm {bpm:.1f} (oficial {bpm_ref:.1f})")
    m = np.mean(res, 0); print(f"  MEDIA pulsos F1 {m[0]:.0%}, compás bien {m[1]:.0%}")


if __name__ == "__main__":
    if sys.argv[1:] == ["evaluar_pulsos"]:
        sys.stdout.reconfigure(encoding="utf-8"); evaluar_pulsos(); sys.exit()
    sys.stdout.reconfigure(encoding="utf-8")
    import soundfile as sf
    d, salida = sys.argv[1], sys.argv[2]
    pistas = {}; sr = None
    for k in INSTR + ["mix"]:
        f = os.path.join(d, ("mezcla" if k == "mix" else k) + ".wav")
        if os.path.exists(f):
            y, sr = sf.read(f, dtype="float32"); pistas[k] = y
    pj = transcribir(pistas, sr, "Prueba", "Prueba")
    json.dump(pj, open(salida, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("escrito", salida)
