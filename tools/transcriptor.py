"""TRANSCRIPTOR entrenado con las partituras oficiales de Rock Band Unplugged (datos: oficiales.py).

Un modelo por instrumento. Entrada: espectrograma de SU pista (mel 96 bandas + semitonos 72 en bajo/guitarra/voz),
100 cuadros/s. Salida por cuadro y por dificultad (Fácil..Experto): empieza nota / carriles R Y G B / se mantiene.
Red: convoluciones 2D sobre frecuencia+tiempo -> convoluciones temporales dilatadas (contexto de ±5 s, para que el
carril siga el contorno de la melodía como hace Harmonix) -> 4 x 6 salidas.

Además un modelo de PULSOS sobre la mezcla (pulso / primer pulso del compás), entrenado con los mapas de tempo oficiales.

Uso:
  venv-ai\\Scripts\\python.exe transcriptor.py entrenar drums|bass|guitar|vocals|pulsos [--pasos 4000]
  venv-ai\\Scripts\\python.exe transcriptor.py evaluar drums|...       (canciones reservadas: nunca vistas al entrenar)
"""
import os, sys, json, time, math, random
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(os.path.dirname(HERE), "datos", "oficiales")
MODELOS = os.path.join(HERE, "modelos")
INSTR = ["drums", "bass", "guitar", "vocals"]
CON_TONO = {"bass", "guitar", "vocals"}
FPS = 100
SEG = 1000                 # 10 s por ejemplo
NOUT = 6                   # empieza, R, Y, G, B, mantiene
DIL = [1, 2, 4, 8, 16, 32, 64, 128, 256, 1, 2, 4]
# segunda versión (VERSION=2): más aumentos, dropout y el modelo se elige por ACIERTO en las reservadas (no por pérdida)
V2 = os.environ.get("VERSION") == "2"
FUGA = .4 if V2 else .25
DROP = .25 if V2 else 0.0


# ------------------------------------------------------------------------------------------ datos
def lista_canciones():
    return sorted(d for d in os.listdir(DATOS) if os.path.exists(os.path.join(DATOS, d, "rasgos.npz"))
                  and os.path.exists(os.path.join(DATOS, d, "partitura.json")))


def reparto(canciones):
    """1 de cada 8 canciones se reserva para evaluar (siempre las mismas)."""
    val = [c for i, c in enumerate(canciones) if i % 8 == 3]
    return [c for c in canciones if c not in val], val


def flujo(M):
    d = np.clip(np.diff(M.astype(np.float32), axis=1), 0, None).sum(0)
    d = np.concatenate([[0], d]); return (d - d.mean()) / (d.std() + 1e-6)


def retraso(R, p):
    """Cuadros que el audio va por detrás de la partitura (se mide con la batería: golpes nítidos)."""
    fl = flujo(R["drums"]); n = len(fl)
    fr = np.array([int(round(g[0] / 10)) for g in p["gemas"]["drums"][3]])
    fr = fr[(fr > 20) & (fr < n - 20)]
    if len(fr) < 50: return 3
    sc = [fl[fr + o].mean() for o in range(-5, 16)]
    return int(np.argmax(sc)) - 5


class Cancion:
    def __init__(self, nombre, inst):
        d = os.path.join(DATOS, nombre)
        R0 = np.load(os.path.join(d, "rasgos.npz")); p = json.load(open(os.path.join(d, "partitura.json"), encoding="utf-8"))
        n = max(R0[k].shape[1] for k in R0.files)               # pistas de distinta duración: igualar
        R = {k: np.pad(R0[k], ((0, 0), (0, n - R0[k].shape[1]))) for k in R0.files}
        self.nombre = nombre; self.inst = inst
        self.lag = retraso(R, p)
        if inst == "pulsos":
            self.X = R["mix"]
            self.T = self.X.shape[1]
            self.Y = objetivos_pulsos(p, self.T, self.lag)
            return
        self.X = R[inst]
        self.Xt = R[inst + "_tono"] if inst in CON_TONO else None
        # pistas para simular la «fuga» de otros instrumentos (como la que deja Demucs)
        self.otras = [R[k] for k in ("drums", "bass", "guitar", "vocals", "fill") if k != inst]
        self.otras_t = [R[k + "_tono"] for k in CON_TONO if k != inst] if inst in CON_TONO else []
        self.T = self.X.shape[1]
        self.gemas = p["gemas"][inst]
        self.Y = objetivos_notas(self.gemas, self.T, self.lag)


def objetivos_notas(gemas4, T, lag):
    Y = np.zeros((4, NOUT, T), np.float32)
    for d in range(4):
        for g in gemas4[d]:
            f = int(round(g[0] / 10)) + lag
            if not 0 <= f < T: continue
            for o, w in ((-1, .4), (0, 1.0), (1, .4)):
                if 0 <= f + o < T: Y[d, 0, f + o] = max(Y[d, 0, f + o], w)
            for b in range(4):
                if g[4] >> b & 1:
                    Y[d, 1 + b, max(0, f - 1):f + 2] = 1
            if g[3] >= 240 and g[2] > 0:                            # nota larga: se mantiene durMs
                Y[d, 5, f:min(T, f + int(g[2] / 10))] = 1
    return Y


def objetivos_pulsos(p, T, lag):
    """canal 0 = pulso (cada 480 ticks), canal 1 = primero del compás (cada 1920, 4/4)."""
    Y = np.zeros((2, T), np.float32)
    tempo = p["tempo"]; fin_ms = T * 10
    for i, (ms, tk, us) in enumerate(tempo):
        nxt = tempo[i + 1][1] if i + 1 < len(tempo) else 10 ** 9
        b = -(-tk // 480) * 480
        while b < nxt:
            m = ms + (b - tk) * us / 480 / 1000
            if m > fin_ms: break
            f = int(round(m / 10)) + lag
            if 0 <= f < T:
                for o, w in ((-1, .5), (0, 1.0), (1, .5)):
                    if 0 <= f + o < T:
                        Y[0, f + o] = max(Y[0, f + o], w)
                        if b % 1920 == 0: Y[1, f + o] = max(Y[1, f + o], w)
            b += 480
    return Y


def lin(x, k=100.0): return np.expm1(x.astype(np.float32)) / k
def log(x, k=100.0): return np.log1p(np.maximum(x, 0) * k)


def ejemplo(c, aug=True, t0=None):
    T = c.T
    if t0 is None: t0 = random.randint(0, max(0, T - SEG))
    sl = slice(t0, t0 + SEG)
    X = c.X[:, sl]
    if c.inst == "pulsos":
        x = X.astype(np.float32)
        if aug: x = log(lin(x) * 10 ** random.uniform(-1, 1))
        return pad(x), pad(c.Y[:, sl])
    if aug:
        g = 10 ** random.uniform(-1, 1)
        L = lin(X) * g
        for o in c.otras:                                           # fuga de otros instrumentos
            if random.random() < .5: L = L + lin(o[:, sl]) * g * random.uniform(0, FUGA)
        x = log(L)
        if V2: x = tapar(x, 12)
    else:
        x = X.astype(np.float32)
    parts = [x]
    if c.Xt is not None:
        xt = c.Xt[:, sl]
        if aug:
            Lt = lin(xt, 1000) * g
            for o in c.otras_t:
                if random.random() < .5: Lt = Lt + lin(o[:, sl], 1000) * g * random.uniform(0, .25)
            xt = log(Lt, 1000)
            if V2:
                k = random.randint(-2, 2)                           # transponer: el carril sigue el contorno, no la nota
                if k > 0: xt = np.roll(xt, k, 0); xt[:k] = 0
                elif k < 0: xt = np.roll(xt, k, 0); xt[k:] = 0
                xt = tapar(xt, 8)
        parts.append(xt.astype(np.float32))
    return pad(np.concatenate(parts, 0)), pad(c.Y[:, :, sl].reshape(4 * NOUT, -1))


def tapar(x, ancho):
    """SpecAugment: una banda de frecuencias y dos ratitos tapados (al valor medio) para no depender de un detalle."""
    x = x.copy()
    if random.random() < .5:
        w = random.randint(1, ancho); a = random.randint(0, x.shape[0] - w); x[a:a + w] = x.mean()
    for _ in range(2):
        if random.random() < .3:
            w = random.randint(5, 25); a = random.randint(0, max(0, x.shape[1] - w)); x[:, a:a + w] = x.mean()
    return x


def pad(a):
    if a.shape[-1] < SEG:
        a = np.concatenate([a, np.zeros(a.shape[:-1] + (SEG - a.shape[-1],), a.dtype)], -1)
    return a


# ------------------------------------------------------------------------------------------ red
def red(nin, nout, h=128, drop=0.0):
    import torch, torch.nn as nn

    class Red(nn.Module):
        def __init__(self):
            super().__init__()
            self.nin = nin
            self.cnn = nn.Sequential(
                nn.Conv2d(1, 16, 3, padding=1), nn.BatchNorm2d(16), nn.ReLU(), nn.MaxPool2d((2, 1)),
                nn.Conv2d(16, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(), nn.MaxPool2d((2, 1)),
                nn.Conv2d(32, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(), nn.MaxPool2d((2, 1)))
            self.proy = nn.Conv1d(32 * (nin // 8), h, 1)
            # contexto temporal: convoluciones dilatadas con residuo (±5 s); en CPU mucho más rápidas que una GRU
            self.tcn = nn.ModuleList([nn.Conv1d(h, h, 3, padding=d, dilation=d) for d in DIL])
            self.nrm = nn.ModuleList([nn.BatchNorm1d(h) for _ in DIL])
            self.sal = nn.Conv1d(h, nout, 1)
            self.drop = nn.Dropout(drop)

        def forward(self, x):                      # x (B, nin, T)
            z = self.cnn(x[:, None])                  # (B, 32, nin/8, T)
            z = z.flatten(1, 2)
            z = torch.relu(self.proy(z))              # (B, h, T)
            for cv, bn in zip(self.tcn, self.nrm):
                z = z + self.drop(torch.relu(bn(cv(z))))
            return self.sal(z)                        # (B, nout, T)
    return Red()


def nin_de(inst):
    return 96 if inst in ("drums", "pulsos") else 96 + 72


def nout_de(inst):
    return 2 if inst == "pulsos" else 4 * NOUT


def normalizar(X, st):
    return (X - st["mu"][:, None]) / st["sd"][:, None]


# ------------------------------------------------------------------------------------------ entrenamiento
def entrenar(inst, pasos=4000, lote=8):
    import torch
    torch.set_num_threads(int(os.environ.get("HILOS", max(1, os.cpu_count() // 2))))   # HILOS=3: dos entrenamientos a la vez
    random.seed(0); np.random.seed(0); torch.manual_seed(0)
    tr, va = reparto(lista_canciones())
    t0 = time.time()
    C = [Cancion(n, inst) for n in tr]
    V = [Cancion(n, inst) for n in va]
    print(f"{inst}: {len(C)} canciones de entrenamiento, {len(V)} reservadas ({time.time() - t0:.0f} s cargando)", flush=True)
    # normalización por banda (de las pistas limpias)
    A = np.concatenate([ejemplo(c, aug=False, t0=c.T // 3)[0] for c in C], 1)
    st = {"mu": A.mean(1).astype(np.float32), "sd": (A.std(1) + 1e-3).astype(np.float32)}
    net = red(nin_de(inst), nout_de(inst), drop=DROP)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3 if V2 else 1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-3, total_steps=pasos, pct_start=0.1)
    pesos = [c.T for c in C]
    bce = torch.nn.functional.binary_cross_entropy_with_logits
    mejor, hist = 1e9, []
    for paso in range(1, pasos + 1):
        net.train()
        lotes = [ejemplo(c) for c in random.choices(C, weights=pesos, k=lote)]
        X = torch.tensor(np.stack([normalizar(x, st) for x, _ in lotes]))
        Y = torch.tensor(np.stack([y for _, y in lotes]))
        out = net(X)
        loss = perdida(out, Y, inst, bce)
        opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); sched.step()
        hist.append(loss.item())
        if paso % 250 == 0 or paso == pasos:
            vl = validar(net, V, st, inst, bce)
            extra = ""
            if V2 and inst != "pulsos":                             # menor es mejor: 1 - acierto medio
                ac = acierto(net, V, st, inst); extra = f"  acierto {ac:.1%}"; vl_sel = 1 - ac
            else:
                vl_sel = vl
            print(f"  paso {paso}/{pasos}  pérdida {np.mean(hist[-250:]):.4f}  reservadas {vl:.4f}{extra}  ({time.time() - t0:.0f} s)", flush=True)
            if vl_sel < mejor:
                mejor = vl_sel; guardar(net, st, inst)
    print(f"{inst}: mejor pérdida en reservadas {mejor:.4f} -> {ruta_modelo(inst)}")


def perdida(out, Y, inst, bce):
    import torch
    if inst == "pulsos":
        return bce(out, Y, pos_weight=torch.tensor([4.0, 8.0])[None, :, None])
    B, _, T = out.shape
    o = out.view(B, 4, NOUT, T); y = Y.view(B, 4, NOUT, T)
    l_on = bce(o[:, :, 0], y[:, :, 0], pos_weight=torch.tensor(6.0))
    m = (y[:, :, 0] >= 1).float()                                 # carriles: solo donde empieza una nota
    l_ln = (bce(o[:, :, 1:5], y[:, :, 1:5], reduction="none").mean(2) * m).sum() / m.sum().clamp(min=1)
    l_su = bce(o[:, :, 5], y[:, :, 5], pos_weight=torch.tensor(2.0)) if inst != "drums" else 0 * l_on
    return l_on + l_ln + 0.5 * l_su


def validar(net, V, st, inst, bce):
    import torch
    net.eval(); ls = []
    with torch.no_grad():
        for c in V:
            for t0 in range(0, max(1, c.T - SEG), SEG * 3):
                x, y = ejemplo(c, aug=False, t0=t0)
                ls.append(perdida(net(torch.tensor(normalizar(x, st)[None])), torch.tensor(y[None]), inst, bce).item())
    return float(np.mean(ls))


def acierto(net, V, st, inst):
    """media en las 4 dificultades de (F1 de notas + carril exacto) / 2, umbral 0.4."""
    import torch
    net.eval(); r = []
    with torch.no_grad():
        for c in V:
            X = normalizar(entrada(c), st)
            P = torch.sigmoid(net(torch.tensor(X[None]))).numpy()[0]
            for d in range(4):
                p, rc, ig, _ = comparar(notas(P, inst, d, .4), c.gemas[d], c.lag)
                r.append((2 * p * rc / max(1e-9, p + rc) + ig) / 2)
    return float(np.mean(r))


def ruta_modelo(inst):
    """Con SUFIJO en el entorno (entrenar/comparar versiones): transcriptor_<inst><SUFIJO>.pt. Si no, el ELEGIDO en
    modelos/elegidos.json (el mejor en comparar_metodos.py) y, si no hay, transcriptor_<inst>.pt."""
    if "SUFIJO" in os.environ:
        return os.path.join(MODELOS, f"transcriptor_{inst}{os.environ['SUFIJO']}.pt")
    try:
        f = json.load(open(os.path.join(MODELOS, "elegidos.json"), encoding="utf-8")).get(inst)
        if f and os.path.exists(os.path.join(MODELOS, f)): return os.path.join(MODELOS, f)
    except (OSError, ValueError):
        pass
    return os.path.join(MODELOS, f"transcriptor_{inst}.pt")


def guardar(net, st, inst):
    import torch
    os.makedirs(MODELOS, exist_ok=True)
    torch.save({"estado": net.state_dict(), "mu": st["mu"], "sd": st["sd"], "inst": inst, "drop": DROP}, ruta_modelo(inst))


_CACHE = {}
def cargar_modelo(inst):
    import torch
    if inst not in _CACHE:
        d = torch.load(ruta_modelo(inst), weights_only=False)
        net = red(nin_de(inst), nout_de(inst)); net.load_state_dict(d["estado"]); net.eval()
        _CACHE[inst] = (net, {"mu": d["mu"], "sd": d["sd"]})
    return _CACHE[inst]


def predecir(inst, X):
    """X (nin, T) -> probabilidades (nout, T); por trozos de 60 s solapados."""
    import torch
    torch.set_num_threads(min(max(1, os.cpu_count() // 2), int(os.environ.get("RBU_HILOS") or 999)))
    net, st = cargar_modelo(inst)
    X = normalizar(X.astype(np.float32), st); T = X.shape[1]
    W, M = 6000, 500
    out = np.zeros((nout_de(inst), T), np.float32)
    with torch.no_grad():
        for a in range(0, T, W):
            lo, hi = max(0, a - M), min(T, a + W + M)
            p = torch.sigmoid(net(torch.tensor(X[None, :, lo:hi]))).numpy()[0]
            out[:, a:min(T, a + W)] = p[:, a - lo:a - lo + min(W, T - a)]
    return out


# ------------------------------------------------------------------------------------------ de probabilidades a notas
# ajustados con evaluar() sobre las 12 reservadas (2026-11-24, modelos de elegidos.json): F1 de Experto 0,91 / 0,94 / 0,89
# PRECISIÓN ANTES QUE CANTIDAD (usuario, 2026-11-24: «la hecha a mano tiene una precisión perfecta… notas que no
# corresponden es una sensación mala»). Experto elegido para >= 92 % de precisión en las 12 oficiales reservadas
# (batería 95/87, bajo 95/93, guitarra 92/86, voz 95/77 precisión/cobertura); el resto, +0,1 sobre el ajuste anterior.
# Antes: {"drums": [.5, .4, .4, .3], "bass": [.4, .5, .4, .5], "guitar": [.5] * 4, "vocals": [.4, .4, .5, .5]}
UMBRAL = {"drums": [.6, .5, .5, .5], "bass": [.5, .6, .5, .6], "guitar": [.6] * 4, "vocals": [.5, .5, .6, .6]}


def picos(on, umbral, sep=5):
    """máximos locales por encima del umbral, al menos sep cuadros entre ellos (el más fuerte gana)."""
    c = np.where((on[1:-1] >= umbral) & (on[1:-1] >= on[:-2]) & (on[1:-1] > on[2:]))[0] + 1
    c = sorted(c, key=lambda i: -on[i]); tom = np.zeros(len(on), bool); out = []
    for i in c:
        if not tom[max(0, i - sep + 1):i + sep].any():
            out.append(i); tom[i] = True
    return sorted(out)


DUDA_RATIO, DUDA_BAJO, DUDA_VENTANA = 1.2, 0.45, 500
# EXIGENCIA (usuario, 2026-11-26: selector del importador). Multiplica los umbrales de UMBRAL y DUDA_BAJO:
# 1 = el equilibrio ajustado; > 1 deja fuera las notas más dudosas (p. ej. distorsión); < 1 deja entrar más
# (pistas tapadas que el modelo no ve claras). Rango del importador: 0,5 a 1,5. Lo fija completar.py por proyecto.
EXIGENCIA = 1.0
EXIGENCIA_RANGO = (0.5, 1.5)


def picos_adaptativos(on, u, bajo=None):
    """Picos >= u, y además los de confianza media (>= DUDA_BAJO) en tramos donde el modelo DUDA DE TODO (en ±5 s hay
    al menos DUDA_RATIO veces más picos medios que seguros): ahí la pista está tapada en la mezcla (ROSE, estribillos:
    guitarra a -9 dB de la mezcla) y los picos medios son notas reales (~70 % en el chart a mano); en el resto son
    sobre todo ruido. 12 oficiales: guitarra 92/84 -> 89/87 % precisión/cobertura; ROSE a mano 82/67 -> 78/76 %."""
    bajo = DUDA_BAJO if bajo is None else bajo
    pk = np.array(picos(on, min(0.3, bajo, u)), int)
    if not len(pk): return []
    c = on[pk]; seg = c >= u; keep = seg.copy()
    for i in np.where((c < u) & (c >= bajo))[0]:
        w = np.abs(pk - pk[i]) <= DUDA_VENTANA
        if (~seg & w).sum() >= DUDA_RATIO * max(1, (seg & w).sum()): keep[i] = True
    return [int(f) for f in pk[keep]]


def notas(P, inst, d, umbral=None, max_carriles=2):
    """P (24, T) -> [(cuadro, carriles, cuadros que se mantiene)] para la dificultad d."""
    o = P[d * NOUT:(d + 1) * NOUT]
    u = umbral if umbral is not None else UMBRAL[inst][d]
    out = []
    for f in picos_adaptativos(o[0], min(.95, u * EXIGENCIA), min(.95, DUDA_BAJO * EXIGENCIA)):
        pl = o[1:5, max(0, f - 1):f + 2].max(1)
        orden = np.argsort(-pl)
        ln = 1 << int(orden[0])
        for b in orden[1:max_carriles]:
            if pl[b] > .5: ln |= 1 << int(b)
        dur = 0
        if inst != "drums":
            k = f + 1
            while k < len(o[5]) and o[5, k] > .5: k += 1
            dur = k - f if k - f >= 20 else 0
        out.append((f, ln, dur))
    return out


def comparar(pred, gemas, lag, tol=5):
    """pred [(cuadro, carriles, dur)], gemas oficiales -> precisión, cobertura, carril igual, comparte carril."""
    ref = [(int(round(g[0] / 10)) + lag, g[4]) for g in gemas]
    usados = set(); tp = igual = comp = 0
    rf = np.array([r[0] for r in ref]) if ref else np.zeros(0)
    for f, ln, _ in pred:
        if not len(rf): break
        j = int(np.argmin(np.abs(rf - f)))
        # el más cercano libre
        cand = [k for k in range(max(0, j - 3), min(len(rf), j + 4)) if k not in usados and abs(rf[k] - f) <= tol]
        if not cand: continue
        k = min(cand, key=lambda k: abs(rf[k] - f)); usados.add(k); tp += 1
        igual += ln == ref[k][1]; comp += (ln & ref[k][1]) > 0
    p = tp / max(1, len(pred)); r = tp / max(1, len(ref))
    return p, r, igual / max(1, tp), comp / max(1, tp)


def entrada(c):
    x = c.X.astype(np.float32)
    if getattr(c, "Xt", None) is not None: x = np.concatenate([x, c.Xt.astype(np.float32)], 0)
    return x


def evaluar(inst, ajustar=True):
    tr, va = reparto(lista_canciones())
    V = [Cancion(n, inst) for n in va]
    Ps = [predecir(inst, entrada(c)) for c in V]
    niv = ["Fácil", "Medio", "Difícil", "Experto"]
    umbrales = []
    for d in range(4):
        cands = [.3, .4, .5, .6, .7] if ajustar else [UMBRAL[inst][d]]
        res = {}
        for u in cands:
            M = np.array([comparar(notas(P, inst, d, u), c.gemas[d], c.lag) for c, P in zip(V, Ps)])
            p, r = M[:, 0].mean(), M[:, 1].mean(); res[u] = (2 * p * r / max(1e-9, p + r), M.mean(0))
        u = max(res, key=lambda k: res[k][0]); umbrales.append(u)
        f1, (p, r, ig, cp) = res[u]
        print(f"  {inst} {niv[d]:8s} umbral {u}: precisión {p:.0%}  cobertura {r:.0%}  (F1 {f1:.0%})  carril igual {ig:.0%}  comparte {cp:.0%}")
    return umbrales


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, inst = sys.argv[1], sys.argv[2]
    pasos = int(sys.argv[sys.argv.index("--pasos") + 1]) if "--pasos" in sys.argv else 4000
    if cmd == "entrenar":
        entrenar(inst, pasos)
    elif cmd == "evaluar":
        u = evaluar(inst)
        print("umbrales:", u)
