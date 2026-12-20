"""¿Qué SEPARADOR da notas más precisas? (plan 2026-11-25, DISEÑO.md «PLAN separadores»)

Con las 12 canciones oficiales RESERVADAS (transcriptor.reparto):
  1. mezcla = suma de las 5 pistas del .ATM oficial (batería, bajo, guitarra, voz y «fill» = acompañamiento)
  2. se separa la mezcla con cada método  -> datos/separadores/<C>/<método>/<inst>.wav (24 kHz mono, como las oficiales)
  3. por instrumento: SDR frente a la pista oficial y, LO QUE DECIDE, precisión/cobertura/F1 de NUESTRO transcriptor
     frente a la partitura de Harmonix (comparar_metodos.puntuar, ±60 ms), por dificultad y por estilo; y tiempo de CPU.
Ojo: el audio oficial es de 24 kHz (nada por encima de 12 kHz); los separadores lo reciben así, todos por igual.

Uso (venv-ai):
  python comparar_separadores.py mezclas
  python comparar_separadores.py separar demucs6 [roformer_sw ...]
  python comparar_separadores.py puntuar [limpia demucs6 roformer_sw ...]   -> datos/separadores/resultado.json + tabla
"""
import os, sys, json, copy, time, tempfile, shutil, subprocess
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oficiales as O, transcriptor as T

DIR = os.path.join(os.path.dirname(HERE), "datos", "separadores")
PESOS = os.path.join(HERE, "modelos_sep")                       # pesos de los separadores (irán en la carpeta portátil)
VPY = sys.executable
INSTR = ("drums", "bass", "guitar", "vocals")
SR_SEP = 44100

# estilo de cada reservada (no viene en los datos del juego; puesto a mano)
ESTILO = {
    "AFAVORHOUSEATLANTIC": "rock alternativo", "BRINGMETOLIFE": "metal / nu metal", "CRUSHCRUSHCRUSH": "pop punk",
    "FLOATON": "indie", "HOLIDAYINCAMBODIA": "punk", "KILLINGJAR": "new wave 80", "LOSINGMYRELIGION": "rock 90",
    "MRBRIGHTSIDE": "indie", "PERFECTDRUG": "industrial / electrónica", "SHESNOTTHERE": "pop 60",
    "THEROCKSHOW": "pop punk", "WAKINGTHEDEMON": "metal / nu metal",
}

# método -> (cómo se ejecuta, {nuestro instrumento: nombre de la pista que saca})
METODOS = {
    "demucs6":     ("demucs", "htdemucs_6s", {"drums": "drums", "bass": "bass", "guitar": "guitar", "vocals": "vocals"}),
    "demucs_ft":   ("demucs", "htdemucs_ft", {"drums": "drums", "bass": "bass", "vocals": "vocals"}),
    "roformer_sw": ("sep", "BS-Roformer-SW.ckpt", {"drums": "drums", "bass": "bass", "guitar": "guitar", "vocals": "vocals"}),
    "roformer_gpu": ("gpu", "BS-Roformer-SW.ckpt", {"drums": "drums", "bass": "bass", "guitar": "guitar", "vocals": "vocals"}),
    "roformer_voz": ("sep", "model_bs_roformer_ep_317_sdr_12.9755.ckpt", {"vocals": "vocals"}),
}


def reservadas():
    return T.reparto(T.lista_canciones())[1]


# ------------------------------------------------------------------------------------------ 1. mezclas
def mezcla(nombre, info):
    """Pistas oficiales (24 kHz) + mezcla 44,1 kHz estéreo para los separadores. Devuelve la ganancia aplicada."""
    import atm
    d = os.path.join(DIR, nombre); os.makedirs(d, exist_ok=True)
    mj = os.path.join(d, "mezcla.json")
    if os.path.exists(mj):
        return json.load(open(mj))["ganancia"]
    tmp = tempfile.mkdtemp(prefix="rbu_sep_")
    try:
        b = open(info["atm"], "rb").read(); h = atm.parse_header(b)
        encs, _ = atm.deinterleave(b, h)
        ys = {}
        for t in range(h["num"]):
            f = os.path.join(tmp, O.PISTAS_ATM[t] + ".at3")
            open(f, "wb").write(atm.track_plain(encs[t], h, t))
            ys[O.PISTAS_ATM[t]] = O.decodificar(f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    n = max(len(y) for y in ys.values())
    m = np.zeros(n, np.float32)
    for y in ys.values(): m[:len(y)] += y
    g = float(min(1.0, 0.95 / max(1e-9, float(np.abs(m).max()))))              # sin saturar; la misma ganancia a las referencias
    ref = os.path.join(d, "oficial"); os.makedirs(ref, exist_ok=True)
    for k, y in ys.items():
        sf.write(os.path.join(ref, k + ".wav"), y * g, O.SR, subtype="FLOAT")
    from scipy.signal import resample_poly
    m44 = resample_poly(m * g, 147, 80).astype(np.float32)        # 24000 * 147/80 = 44100
    sf.write(os.path.join(d, "mezcla.wav"), np.stack([m44, m44], 1), SR_SEP, subtype="PCM_16")
    json.dump({"ganancia": g, "s": n / O.SR, "pistas": list(ys)}, open(mj, "w"))
    return g


# ------------------------------------------------------------------------------------------ 2. separar
def a_24k_mono(path):
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    y = y.mean(1)
    if sr != O.SR:
        from scipy.signal import resample_poly
        from math import gcd
        k = gcd(sr, O.SR); y = resample_poly(y, O.SR // k, sr // k).astype(np.float32)
    return y


def separar(metodo, nombre):
    tipo, modelo, mapa = METODOS[metodo]
    d = os.path.join(DIR, nombre); out = os.path.join(d, metodo)
    tj = os.path.join(out, "tiempo.json")
    if os.path.exists(tj):
        return json.load(open(tj))["s"]
    tmp = tempfile.mkdtemp(prefix="rbu_sep_", dir=DIR)
    try:
        mez = os.path.join(d, "mezcla.wav")
        t0 = time.time()
        if tipo == "demucs":
            subprocess.run([VPY, "-m", "demucs", "-n", modelo, "-o", tmp, mez], check=True,
                           stdout=subprocess.DEVNULL)
            src = os.path.join(tmp, modelo, "mezcla")
            ficheros = {k: os.path.join(src, v + ".wav") for k, v in mapa.items()}
        elif tipo == "gpu":                                   # mismo modelo, en la GPU (separar_roformer.py, otro Python)
            import importar as I
            import gpu_pack as GP
            env = dict(os.environ, RBU_GPU_PACK=GP.ruta(GP.elegir()[0]))      # el paquete de la tarjeta (tools\gpu)
            r = subprocess.run([I.VPY, os.path.join(HERE, "separar_roformer.py"), mez, tmp, "gpu", PESOS, modelo],
                               capture_output=True, text=True, env=env)
            info = json.loads(r.stdout.strip().splitlines()[-1])
            if not info.get("ok"): raise SystemExit(f"GPU: {info}")
            t0 = time.time() - info["s"]
            ficheros = {k: os.path.join(tmp, v + ".wav") for k, v in mapa.items()}
        else:
            from audio_separator.separator import Separator
            # solapamiento: el que trae el .yaml del modelo (BS-Roformer-SW: num_overlap 2)
            s = Separator(model_file_dir=PESOS, output_dir=tmp, log_level=30)
            s.load_model(model_filename=modelo)                       # (descarga la 1.ª vez: fuera del cronómetro)
            t0 = time.time()
            hechos = s.separate(mez)
            ficheros = {}
            for f in hechos:
                f = f if os.path.isabs(f) else os.path.join(tmp, f)
                for k, v in mapa.items():
                    if f"({v})" in os.path.basename(f).lower():
                        ficheros[k] = f
        seg = time.time() - t0
        os.makedirs(out, exist_ok=True)
        for k, f in ficheros.items():
            sf.write(os.path.join(out, k + ".wav"), a_24k_mono(f), O.SR, subtype="FLOAT")
        json.dump({"s": seg, "pistas": sorted(ficheros)}, open(tj, "w"))
        return seg
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------------------------------ 3. puntuar
def sdr(ref, est):
    n = min(len(ref), len(est)); r, e = ref[:n].astype(np.float64), est[:n].astype(np.float64)
    return float(10 * np.log10((r @ r + 1e-9) / ((r - e) @ (r - e) + 1e-9)))


def puntuar_cancion(metodo, nombre, inst):
    import completar as CP, proyecto as P, comparar_metodos as CM
    d = os.path.join(DIR, nombre)
    src = os.path.join(d, "oficial" if metodo == "limpia" else metodo, inst + ".wav")
    if not os.path.exists(src):
        return None
    p = json.load(open(os.path.join(O.SALIDA, nombre, "partitura.json")))
    y, sr = sf.read(src, dtype="float32")
    ref_y, _ = sf.read(os.path.join(d, "oficial", inst + ".wav"), dtype="float32")
    pj = CM.proyecto_de(p); f = CP._Rejilla(P.mapa_tiempo(pj)).m.ms_de
    pm = copy.deepcopy(pj); CP.generar(pm, inst, y, sr, informe=lambda *_: None)
    niveles = []
    for lv in range(4):
        ref = [(x[0], x[4] & 15) for x in p["gemas"][inst][lv]]
        niveles.append(CM.puntuar([(f(g["t"]), g["lanes"]) for g in pm["niveles"][lv][inst]["gemas"]], ref))
    return {"sdr": sdr(ref_y, y), "niveles": niveles}


def tabla(res):
    print("\n== EXPERTO (media de las reservadas): precisión / cobertura / F1 / color exacto · SDR dB · seg. de CPU")
    for inst in INSTR:
        print(f"\n  {inst}")
        for m, r in res.items():
            filas = [v[inst] for v in r["canciones"].values() if v.get(inst)]
            if not filas: continue
            x = np.mean([f["niveles"][3][:4] for f in filas], 0)
            sd = np.mean([f["sdr"] for f in filas]) if m != "limpia" else float("nan")
            print(f"    {m:13s} " + " / ".join(f"{v:.3f}" for v in x) + f" · {sd:5.1f} dB · {r.get('seg', 0):5.0f} s"
                  + f"  ({len(filas)} canc.)")
        print("    por estilo (F1 Experto):")
        estilos = sorted(set(ESTILO.values()))
        for m, r in res.items():
            fl = []
            for e in estilos:
                v = [c[inst]["niveles"][3][2] for n, c in r["canciones"].items() if ESTILO.get(n) == e and c.get(inst)]
                fl.append(f"{e[:10]} {np.mean(v):.2f}" if v else f"{e[:10]}  -  ")
            print(f"      {m:13s} " + " | ".join(fl))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(DIR, exist_ok=True); os.makedirs(PESOS, exist_ok=True)
    orden, args = sys.argv[1], sys.argv[2:]
    va = reservadas(); cs = O.canciones()
    if orden == "mezclas":
        for n in va:
            print(n, f"ganancia {mezcla(n, cs[n]):.3f}", flush=True)
    elif orden == "separar":
        solo = os.environ.get("SOLO")
        for m in args:
            for n in va:
                if solo and n not in solo.split(","): continue
                mezcla(n, cs[n])
                print(f"{m} {n}: {separar(m, n):.0f} s", flush=True)
    elif orden == "puntuar":
        rj = os.path.join(DIR, "resultado.json")
        res = json.load(open(rj)) if os.path.exists(rj) else {}
        for m in args or ["limpia"] + list(METODOS):
            r = res.setdefault(m, {"canciones": {}})
            ts = []
            for n in va:
                c = r["canciones"].setdefault(n, {})
                tj = os.path.join(DIR, n, m, "tiempo.json")
                if os.path.exists(tj): ts.append(json.load(open(tj))["s"])
                for inst in INSTR:
                    if inst in c and not os.environ.get("REHACER"): continue
                    v = puntuar_cancion(m, n, inst)
                    if v is None: continue
                    c[inst] = v
                    print(f"  {m} {n} {inst}: F1 X {v['niveles'][3][2]:.3f} · SDR {v['sdr']:.1f}", flush=True)
                json.dump(res, open(rj, "w"))
            if ts: r["seg"] = float(np.mean(ts))
            json.dump(res, open(rj, "w"))
        tabla(res)
    elif orden == "tabla":
        tabla(json.load(open(os.path.join(DIR, "resultado.json"))))


if __name__ == "__main__":
    main()
