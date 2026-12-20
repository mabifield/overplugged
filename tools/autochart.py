"""Partituras automáticas de BATERÍA y VOZ a partir de pistas separadas (Demucs), alineadas al tempo del .chart.

Salida: JSON [{t (ticks 480), lanes (1 rojo, 2 amarillo, 4 verde, 8 azul), len (ticks)}] para chart2rbu --drums/--vocals.

Criterios (imitando las oficiales de RBU, ver DISEÑO.md):
  * Batería Experto ~3-4,5 notas/s; bombo -> verde, caja -> amarillo, charles/ride -> rojo, platos fuertes -> azul;
    como mucho 2 carriles a la vez; rejilla de 1/16 (120 ticks) y charles solo en corcheas.
  * Voz muy escasa (Wake Up Dead Experto: 93 gemas en 152 compases): como mucho 2 por compás, en los ataques
    cantados más claros; carril por altura (cuartiles de toda la canción); notas largas si la sílaba se sostiene.

Uso: python autochart.py <carpeta_custom (notes.chart)> <stems_dir> <salida_dir>
"""
import sys, os, json
import numpy as np
import soundfile as sf
from scipy.signal import stft, medfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chart2rbu import parse_chart, TempoMap, RES_OUT

SR = 44100
HOP = 441          # 10 ms


def load_mono(path):
    x, sr = sf.read(path, always_2d=True)
    x = x.mean(axis=1)
    if sr != SR:
        raise SystemExit(f"{path}: {sr} Hz (se esperaba {SR})")
    return x


def band_flux(x, bands, n_fft=2048):
    f, t, Z = stft(x, fs=SR, nperseg=n_fft, noverlap=n_fft - HOP, boundary=None, padded=False)
    mag = np.log1p(np.abs(Z) * 100)
    out = []
    for lo, hi in bands:
        sel = (f >= lo) & (f < hi)
        e = mag[sel].sum(axis=0)
        fl = np.maximum(0, np.diff(e, prepend=e[0]))
        out.append(fl)
    times = t
    return times, out, mag, f


def pick(env, times, k=1.6, min_gap_s=0.06, win=31):
    base = medfilt(env, win) if len(env) > win else np.median(env) * np.ones_like(env)
    thr = base + k * np.std(env)
    peaks = []
    last = -1e9
    for i in range(1, len(env) - 1):
        if env[i] > thr[i] and env[i] >= env[i - 1] and env[i] >= env[i + 1]:
            if times[i] - last >= min_gap_s:
                peaks.append((times[i], env[i]))
                last = times[i]
    return peaks


def to_tick(tm, sec, grid):
    t_chart = tm.tick_from_ms(sec * 1000.0)
    t480 = t_chart * RES_OUT / tm.res
    return int(round(t480 / grid) * grid)


def drums(tm, path):
    x = load_mono(path)
    times, (kick, snare, hats), mag, f = band_flux(x, [(30, 150), (180, 2500), (6000, 16000)])
    total = sum(e for e in (kick, snare, hats))
    slots = {}
    for name, env, lane, k in (("kick", kick, 4, 1.4), ("snare", snare, 2, 1.4), ("hat", hats, 1, 1.2)):
        sd = float(np.std(env)) or 1.0
        for s, v in pick(env, times, k=k):
            v = v / sd                                  # fuerza relativa a su banda
            g = 120
            tk = to_tick(tm, s, g)
            if name == "hat" and tk % 240:      # charles solo en corcheas
                continue
            slots.setdefault(tk, {})[name] = max(v, slots.get(tk, {}).get(name, 0))
    # platos fuertes: picos muy altos en agudos -> azul
    hp = pick(hats, times, k=6.0, min_gap_s=1.0)
    crash = {to_tick(tm, s, 120) for s, v in hp}
    out = []
    for tk in sorted(slots):
        d = slots[tk]
        lanes = 0
        if "kick" in d and "snare" in d and min(d["kick"], d["snare"]) < 4.0:
            # coinciden: la banda grave suele captar el cuerpo de la caja -> solo el más fuerte
            if d["kick"] > d["snare"] * 1.3: d.pop("snare")
            else: d.pop("kick")
        if "kick" in d: lanes |= 4
        if "snare" in d: lanes |= 2
        if tk in crash: lanes |= 8
        elif "hat" in d and lanes == 0: lanes |= 1
        bits = [b for b in (2, 4, 8, 1) if lanes & b][:2]          # prioridad: caja, bombo, plato, charles
        lanes = sum(bits)
        if lanes:
            out.append({"t": tk, "lanes": lanes, "len": 0})
    # densidad máxima ~4,5/s: quitar charles sueltos de sobra
    dur = len(x) / SR
    while len(out) / max(dur, 1) > 4.5:
        cand = [i for i, g in enumerate(out) if g["lanes"] == 1]
        if not cand: break
        out.pop(cand[len(cand) // 2])
    return out


def yin_pitch(seg, sr=SR, fmin=80, fmax=1000):
    n = len(seg)
    if n < 2048: return None
    seg = seg[:4096] - seg[:4096].mean()
    w = len(seg) // 2
    d = np.array([np.sum((seg[:w] - seg[tau:tau + w]) ** 2) for tau in range(1, int(sr / fmin))])
    cm = d * np.arange(1, len(d) + 1) / np.maximum(np.cumsum(d), 1e-9)
    lo = int(sr / fmax)
    tau = np.argmin(cm[lo:]) + lo
    if cm[tau] > 0.35: return None
    return sr / (tau + 1)


def vocals(tm, path):
    x = load_mono(path)
    times, (vf,), mag, f = band_flux(x, [(200, 4000)])
    rms = np.sqrt(np.convolve(x ** 2, np.ones(HOP * 5) / (HOP * 5), mode="same"))[::HOP][:len(times)]
    voiced = rms > np.percentile(rms, 60)
    peaks = [(s, v) for s, v in pick(vf, times, k=1.0, min_gap_s=0.25) if voiced[min(int(s * 100), len(voiced) - 1)]]
    cand = []
    for s, v in peaks:
        i0 = int(s * SR)
        p = yin_pitch(x[i0 + 2000:i0 + 2000 + 4096])
        # duración de la sílaba: mientras siga sonando
        j = int(s * 100)
        while j < len(voiced) and voiced[j]: j += 1
        cand.append((s, v, p, j / 100.0 - s))
    pitched = [c for c in cand if c[2]]
    if not pitched:
        return []
    qs = np.percentile([c[2] for c in pitched], [25, 50, 75])
    # como mucho 2 por compás: los ataques más fuertes
    by_bar = {}
    for s, v, p, d in pitched:
        tk = to_tick(tm, s, 240)
        by_bar.setdefault(tk // 1920, []).append((v, tk, p, d))
    out = []
    for bar in sorted(by_bar):
        best = sorted(by_bar[bar], reverse=True)[:2]
        for v, tk, p, d in sorted(best, key=lambda z: z[1]):
            lane = [1, 2, 4, 8][int(np.searchsorted(qs, p))]
            dur_t = to_tick(tm, d, 120) if d > 0.6 else 0
            out.append({"t": tk, "lanes": lane, "len": int(min(dur_t, 1920))})
    # sin duplicados de tick
    seen = set(); res = []
    for g in out:
        if g["t"] not in seen:
            seen.add(g["t"]); res.append(g)
    return res


if __name__ == "__main__":
    folder, stems, outd = sys.argv[1:4]
    song, sec = parse_chart(os.path.join(folder, "notes.chart"))
    tm = TempoMap(sec.get("SyncTrack", []), int(song.get("Resolution", 192)))
    os.makedirs(outd, exist_ok=True)
    d = drums(tm, os.path.join(stems, "drums.wav"))
    json.dump(d, open(os.path.join(outd, "drums.json"), "w"))
    v = vocals(tm, os.path.join(stems, "vocals.wav"))
    json.dump(v, open(os.path.join(outd, "vocals.json"), "w"))
    from collections import Counter
    print("bateria:", len(d), "gemas, carriles", Counter(g["lanes"] for g in d).most_common(6))
    print("voz:", len(v), "gemas, carriles", Counter(g["lanes"] for g in v).most_common(4), "largas", sum(1 for g in v if g["len"]))
