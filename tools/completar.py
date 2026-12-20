"""Crear con el MODELO ENTRENADO (transcriptor.py, aprendido de las 98 canciones oficiales) una pista que le falta a una
custom: p. ej. la voz de una canción de Rock Band/Clone Hero que se descargó sin voz.

  - Usa el audio separado de ESA pista (<ZNOMBRE>/wav/<inst>.wav o el que dé el importador) y el MAPA DE TEMPO de la
    propia canción (no lo reinventa: las demás pistas no se mueven).
  - Las 4 dificultades salen del modelo (aprendió cada una de las oficiales); frases de estrella como las de Harmonix.
  - Batería/bajo/guitarra a la rejilla de semicorcheas; la voz sin rejilla (como en las oficiales).

Uso suelto (proyecto ya importado):  python completar.py <ZNOMBRE> <drums|bass|guitar|vocals>
  -> reescribe esa pista en el proyecto (copia en historial), compila, estrellas, zip y laboratorio (como el editor).
"""
import os, sys, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

NOMBRES = {"drums": "batería", "bass": "bajo", "guitar": "guitarra", "vocals": "voz"}


def modelo_disponible(inst):
    """Elige el fichero del modelo: transcriptor_<inst>.pt (el elegido como mejor) o, si no, la versión 2."""
    import transcriptor as T
    if os.environ.get("MODELO_SUFIJO") is not None:          # para comparar versiones (comparar_metodos.py)
        suf = os.environ["MODELO_SUFIJO"]
        return suf if os.path.exists(os.path.join(T.MODELOS, f"transcriptor_{inst}{suf}.pt")) else None
    os.environ.pop("SUFIJO", None)                           # sin SUFIJO: transcriptor usa modelos/elegidos.json
    r = T.ruta_modelo(inst)
    return os.path.basename(r) if os.path.exists(r) else None


def falta_en_proyecto(pj, inst):
    """Una pista "falta" si en Experto solo tiene la gema de relleno (o nada)."""
    nv = pj["niveles"][3].get(inst)
    return not nv or len(nv.get("gemas", [])) <= 1


def hay_audio(y):
    y = np.asarray(y, np.float32)
    if y.ndim == 2: y = y.mean(1)
    return len(y) > 0 and float(np.sqrt(np.mean(y.astype(np.float64) ** 2))) > 1e-4


class _Rejilla:
    """Adaptador: el transcriptor pide rj.tick(ms); aquí sale del mapa de tempo del proyecto."""
    def __init__(self, mapa):
        from ia_tramo import Mapa
        self.m = Mapa(mapa)
    def tick(self, ms): return self.m.tick_de(ms)
    def ms_de(self, tk): return self.m.ms_de(tk)


MARGEN_FINAL_MS = 5500          # el importador exige >= 5 s de audio tras la última nota (si no, el juego se congela)


def recortar_final(gemas, ms_de, audio_ms):
    """Quita (o acorta) las notas que no dejan MARGEN_FINAL_MS de audio detrás. Devuelve la lista nueva."""
    lim = audio_ms - MARGEN_FINAL_MS; out = []
    for g in gemas:
        if ms_de(g["t"]) > lim: continue
        if g.get("len") and ms_de(g["t"] + g["len"]) > lim:
            g = dict(g, len=0)
        out.append(g)
    return out


def aplicar_reglas(pj, inst, mapa=None):
    """Reglas de jugabilidad sobre lo que escribe el modelo, en las 4 dificultades: acordes de una mano y alternancia
    (batería: bateria.py; resto: alternar.py) y, en Experto, los límites de The Trooper (humanizar.py, guía = Difícil)."""
    import proyecto as P, alternar as A, bateria as B, humanizar as H
    ms_de = A.ms_de_mapa(mapa or P.mapa_tiempo(pj))
    for d in range(4):
        g = sorted(pj["niveles"][d][inst]["gemas"], key=lambda x: x["t"])
        if inst == "drums": B.acordes_dos_manos(g, ms_de)
        if d == 3:
            H.humanizar(g, ms_de, {x["t"] for x in pj["niveles"][2][inst]["gemas"]}, inst)
        elif inst == "drums":
            B.alternar(g, ms_de)
        else:
            A.alternar(g, ms_de)
        pj["niveles"][d][inst]["gemas"] = g
    _separar_colas(pj, ms_de)                               # hueco tras las notas largas (también lo hace el compilador)


def _separar_colas(pj, ms_de=None):
    """proyecto.separar_colas; si el editor se abrió antes de que existiera (módulo viejo en memoria), se recarga."""
    import importlib, proyecto as P
    if not hasattr(P, "separar_colas"): P = importlib.reload(P)
    return P.separar_colas(pj, ms_de)


def fijar_exigencia(pj):
    """Exigencia del proyecto (pj["exigencia"], la elige el usuario al importar; 1 por defecto) -> transcriptor."""
    import transcriptor as T
    lo, hi = T.EXIGENCIA_RANGO
    T.EXIGENCIA = min(hi, max(lo, float(pj.get("exigencia", 1.0) or 1.0)))
    return T.EXIGENCIA


def generar(pj, inst, y, sr, informe=print):
    """Rellena pj["niveles"][0..3][inst] con lo que transcribe el modelo. Devuelve [notas por dificultad]."""
    import oficiales as O, transcriptor as T, transcribir as TR, proyecto as P
    suf = modelo_disponible(inst)
    if suf is None:
        raise RuntimeError(f"no hay modelo entrenado para {NOMBRES[inst]}")
    if os.environ.get("MODELO_SUFIJO") is not None: os.environ["SUFIJO"] = suf
    x = TR.a_24k(y, sr)
    X = O.mel(x).astype(np.float32)
    if inst in T.CON_TONO:
        X = np.concatenate([X, O.tono(x).astype(np.float32)], 0)
    Pr = T.predecir(inst, X)
    fijar_exigencia(pj)
    import sencillez                                        # barra «Más completa» del importador (por instrumento)
    T.EXIGENCIA = min(T.EXIGENCIA_RANGO[1], max(T.EXIGENCIA_RANGO[0],
                      T.EXIGENCIA * sencillez.factor((pj.get("sencillez") or {}).get(inst, 0))))
    rj = _Rejilla(P.mapa_tiempo(pj))
    cuenta = []
    audio_ms = len(y if np.ndim(y) == 1 else y[:, 0]) / sr * 1000
    for d in range(4):
        g = recortar_final(TR.quitar_mudas(TR.notas_instrumento(Pr, inst, d, rj, T.UMBRAL[inst][d]), y, sr, rj.m.ms_de),
                           rj.m.ms_de, audio_ms)
        import botones; botones.aplicar(inst, X, g, rj.m.ms_de, d)   # QUÉ botón (2026-12-02)
        if not g:                                                   # REGLA: ninguna pista vacía
            g = [{"t": int(pj["end_tick"]) - 1920, "lanes": 1, "len": 0}]
        pj["niveles"][d][inst] = {"gemas": g, "estrella": [], "solos": []}
    import variedad                                         # colores por tono si sale plano + acordes donde suena fuerte
    variedad.enriquecer(pj, inst, y, sr, rj.m.ms_de, informe)
    aplicar_reglas(pj, inst)
    for d in range(4): cuenta.append(len(pj["niveles"][d][inst]["gemas"]))
    sp = TR.frases_estrella(pj["niveles"][3][inst]["gemas"], 14 if inst == "vocals" else 9)
    for d in range(4):
        ts = [x["t"] for x in pj["niveles"][d][inst]["gemas"]]
        pj["niveles"][d][inst]["estrella"] = [[a, b] for a, b in sp if any(a <= t <= b for t in ts)]
    informe(f"{NOMBRES[inst]} creada por el modelo ({suf}): Fácil/Medio/Difícil/Experto "
            + "/".join(map(str, cuenta)) + f" notas, {len(sp)} frases de estrella")
    return cuenta


_PRED, _PRED_X = {}, {}
def prediccion(inst, wav):
    """Probabilidades del modelo para un wav (caché por fichero y fecha: regenerar tramos en el editor es inmediato)."""
    import soundfile as sf, oficiales as O, transcriptor as T, transcribir as TR
    clave = (inst, os.path.abspath(wav), os.path.getmtime(wav))
    if clave not in _PRED:
        suf = modelo_disponible(inst)
        if suf is None: raise RuntimeError(f"no hay modelo entrenado para {NOMBRES[inst]}")
        if os.environ.get("MODELO_SUFIJO") is not None: os.environ["SUFIJO"] = suf
        y, sr = sf.read(wav, dtype="float32")
        x = TR.a_24k(y, sr)
        X = O.mel(x).astype(np.float32)
        if inst in T.CON_TONO: X = np.concatenate([X, O.tono(x).astype(np.float32)], 0)
        _PRED[clave] = T.predecir(inst, X); _PRED_X[clave] = X
    return _PRED[clave]


def generar_editor(pj, mapa, wav, inst, nivel, ms0, ms1, detalle=1.0):
    """Para el editor: notas del modelo para UNA dificultad, solo en [ms0, ms1), con las reglas de jugabilidad
    (manos; batería con su regla; límites de The Trooper en Experto). Devuelve el mismo formato que ia_generar.
    detalle (barra «Sencilla ↔ Completa» del editor, 2026-11-29): < 1 baja el umbral del modelo (entran notas que oye con
    menos seguridad); el lado «sencilla» lo hace el editor quitando notas de las generadas, no aquí."""
    import transcriptor as T, transcribir as TR, alternar as A
    P_ = prediccion(inst, wav)
    fijar_exigencia(pj)
    T.EXIGENCIA = min(T.EXIGENCIA_RANGO[1], max(T.EXIGENCIA_RANGO[0], T.EXIGENCIA * float(detalle or 1.0)))
    rj = _Rejilla(mapa); ms_de = rj.m.ms_de
    import soundfile as sf
    g = TR.notas_instrumento(P_, inst, nivel, rj, T.UMBRAL[inst][nivel])
    import botones                                          # QUÉ botón, sobre la pista entera (necesita el contexto)
    botones.aplicar(inst, _PRED_X[(inst, os.path.abspath(wav), os.path.getmtime(wav))], g, ms_de, nivel)
    g = [x for x in g if ms0 <= ms_de(x["t"]) < ms1]
    g = recortar_final(g, ms_de, sf.info(wav).duration * 1000)
    if g:
        y_, sr_ = sf.read(wav, dtype="float32")
        g = TR.quitar_mudas(g, y_, sr_, ms_de)
    # reglas de jugabilidad con las notas vecinas de fuera del tramo como contexto
    if inst in ("guitar", "vocals") and g:
        import variedad
        y, sr = sf.read(wav, dtype="float32")
        tmp = {"niveles": [{inst: {"gemas": g if d == nivel else []}} for d in range(4)]}
        variedad.enriquecer(tmp, inst, y, sr, ms_de, informe=lambda *_: None)
        g = tmp["niveles"][nivel][inst]["gemas"]
    fuera = [dict(x) for x in pj["niveles"][nivel][inst]["gemas"] if not (ms0 <= ms_de(x["t"]) < ms1)]
    todo = sorted(fuera + g, key=lambda x: x["t"])
    if inst == "drums":
        import bateria as B; B.acordes_dos_manos(g, ms_de)
    if nivel == 3:
        import humanizar as H
        guia = {x["t"] for x in pj["niveles"][2][inst]["gemas"]}
        H.humanizar(todo, ms_de, guia, inst)
    elif inst == "drums":
        import bateria as B; B.alternar(todo, ms_de)
    else:
        A.alternar(todo, ms_de)
    import proyecto as P
    tmp = {"niveles": [{k: {"gemas": todo if k == inst else []} for k in P.ORDER}]}
    _separar_colas(tmp, ms_de)
    todo = tmp["niveles"][0][inst]["gemas"]
    g = [x for x in todo if ms0 <= ms_de(x["t"]) < ms1]
    from collections import Counter
    seg = max(0.001, (min(ms1, ms_de(pj["end_tick"])) - ms0) / 1000)
    info = {"notas": len(g), "por_seg": round(len(g) / seg, 2), "largas": sum(1 for x in g if x["len"]),
            "carriles": dict(Counter(x["lanes"] for x in g)),
            "modo": f"el modelo entrenado con las canciones oficiales ({modelo_disponible(inst)})"}
    return {"ok": True, "gemas": [{"t": int(x["t"]), "lanes": int(x["lanes"]), "len": int(x["len"])} for x in g], "info": info}


if __name__ == "__main__":
    import soundfile as sf, copy
    sys.stdout.reconfigure(encoding="utf-8")
    import editor as E
    n, inst = sys.argv[1], sys.argv[2]
    pj = E.cargar(n)["proyecto"]
    y, sr = sf.read(os.path.join(E.BUILD, n, "wav", inst + ".wav"), dtype="float32")
    if not hay_audio(y):
        raise SystemExit(f"la pista de audio de {NOMBRES[inst]} está en silencio: no hay nada que transcribir")
    generar(pj, inst, y, sr)
    r = E.guardar(n, pj)
    print("guardado" if r["ok"] else f"ERROR: {r['errores']}", r.get("destinos", ""), r.get("avisos", ""))
