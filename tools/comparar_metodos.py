"""¿Qué genera mejor una pista: el método antiguo del editor (ia_generar, reglas) o el MODELO ENTRENADO (completar.py)?

Con las 12 canciones oficiales RESERVADAS (el modelo no las vio al entrenar: transcriptor.reparto):
  - audio de cada pista sacado del .ATM oficial (caché en datos/comparar/<C>/<inst>.wav)
  - los dos métodos sobre el MISMO mapa de tempo real (solo se juzgan las notas)
  - contra la partitura de Harmonix, por dificultad: precisión, cobertura, F1 (±60 ms, mejor desfase global por canción
    y método en ±100 ms), color exacto (de las acertadas) y densidad relativa (notas generadas / oficiales).
Uso: python comparar_metodos.py drums bass guitar [vocals]      -> datos/comparar/resultado_<inst>.json + tabla
"""
import os, sys, json, copy, tempfile, shutil
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oficiales as O, transcriptor as T

DIR = os.path.join(os.path.dirname(HERE), "datos", "comparar")
TOL = 60


def wavs(nombre, info):
    import atm
    d = os.path.join(DIR, nombre)
    if all(os.path.exists(os.path.join(d, k + ".wav")) for k in ("drums", "bass", "guitar", "vocals")):
        return d
    os.makedirs(d, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="rbu_cmp_")
    try:
        b = open(info["atm"], "rb").read(); h = atm.parse_header(b)
        encs, _ = atm.deinterleave(b, h)
        for t in range(h["num"]):
            k = O.PISTAS_ATM[t]
            if k not in ("drums", "bass", "guitar", "vocals"): continue
            f = os.path.join(tmp, k + ".at3")
            open(f, "wb").write(atm.track_plain(encs[t], h, t))
            sf.write(os.path.join(d, k + ".wav"), O.decodificar(f), O.SR, subtype="PCM_16")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return d


def proyecto_de(p):
    """Proyecto vacío con el mapa de tempo oficial (ticks a 480 por negra, 4/4)."""
    sync = ["0 = TS 4 2"] + [f"{int(t)} = B {int(round(60e6 / us * 1000))}" for _, t, us in p["tempo"]]
    last = max(x[1] for k in p["gemas"] for d in p["gemas"][k] for x in d)
    niveles = [{k: {"gemas": [], "estrella": [], "solos": []} for k in ("drums", "bass", "guitar", "vocals")} for _ in range(4)]
    return {"res": 480, "sync": sync, "end_tick": int((last // 1920 + 3) * 1920), "niveles": niveles,
            "titulo": "x", "artista": "x"}


def puntuar(pred_ms, ref):
    """pred_ms [(ms, lanes)], ref [(ms, lanes)] -> (precisión, cobertura, F1, color exacto, densidad) con el mejor desfase."""
    if not pred_ms or not ref:
        return [0, 0, 0, 0, len(pred_ms) / max(1, len(ref))]
    rm = np.array([r[0] for r in ref]); best = None
    for off in range(-100, 101, 10):
        usados = set(); tp = igual = 0
        for ms, ln in pred_ms:
            m = ms + off; j = int(np.searchsorted(rm, m))
            cand = [k for k in (j - 1, j, j + 1, j - 2, j + 2) if 0 <= k < len(rm) and k not in usados and abs(rm[k] - m) <= TOL]
            if not cand: continue
            k = min(cand, key=lambda k: abs(rm[k] - m)); usados.add(k); tp += 1; igual += ln == ref[k][1]
        if best is None or tp > best[0]: best = (tp, igual)
    tp, igual = best
    p, r = tp / len(pred_ms), tp / len(ref)
    return [p, r, 2 * p * r / max(1e-9, p + r), igual / max(1, tp), len(pred_ms) / len(ref)]


def main():
    import ia_generar as G, completar as CP, proyecto as P
    insts = [a for a in sys.argv[1:] if a in ("drums", "bass", "guitar", "vocals")]
    canciones = O.canciones()
    _, va = T.reparto(T.lista_canciones())
    for inst in insts:
        res = {"antiguo": [[] for _ in range(4)], "modelo": [[] for _ in range(4)]}
        for nombre in va:
            p = json.load(open(os.path.join(O.SALIDA, nombre, "partitura.json")))
            d = wavs(nombre, canciones[nombre])
            wav = os.path.join(d, inst + ".wav")
            y, sr = sf.read(wav, dtype="float32")
            pj = proyecto_de(p); mapa = P.mapa_tiempo(pj); f = CP._Rejilla(mapa).m.ms_de
            # modelo
            pm = copy.deepcopy(pj); CP.generar(pm, inst, y, sr, informe=lambda *_: None)
            for lv in range(4):
                ref = [(x[0], x[4] & 15) for x in p["gemas"][inst][lv]]
                res["modelo"][lv].append(puntuar([(f(g["t"]), g["lanes"]) for g in pm["niveles"][lv][inst]["gemas"]], ref))
                if os.environ.get("SOLO_MODELO"):
                    res["antiguo"][lv].append([0, 0, 0, 0, 0]); continue
                r = G.generar(pj, mapa, wav, inst, lv, 0, 1e9, "alta")
                res["antiguo"][lv].append(puntuar([(f(g["t"]), g["lanes"]) for g in r["gemas"]] if r["ok"] else [], ref))
            print(f"  {inst} {nombre}: modelo F1 X {res['modelo'][3][-1][2]:.2f} · antiguo {res['antiguo'][3][-1][2]:.2f}", flush=True)
        os.makedirs(DIR, exist_ok=True)
        json.dump(res, open(os.path.join(DIR, f"resultado_{inst}{os.environ.get('MODELO_SUFIJO', '')}.json"), "w"))
        print(f"\n== {inst}  (media de {len(va)} canciones reservadas)   precisión / cobertura / F1 / color exacto / densidad")
        for lv in range(4):
            for m in ("antiguo", "modelo"):
                a = np.mean(res[m][lv], 0)
                print(f"  {['Fácil', 'Medio', 'Difícil', 'Experto'][lv]:8s} {m:8s} " + " / ".join(f"{x:.2f}" for x in a))
        print(flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
