"""REENTRENAR CON AUDIO SEPARADO DE VERDAD (idea 1 del plan de separadores, 2026-11-26).

El transcriptor se entrenó con las pistas de estudio LIMPIAS (más una fuga simulada), pero en el importador recibe pistas
separadas por RoFormer, con sus artefactos. Aquí:
  1. preparar N   -> N canciones de ENTRENAMIENTO (nunca las 12 reservadas): mezcla de sus pistas oficiales ->
                     RoFormer en la GPU -> rasgos (mel + semitonos) en datos/oficiales/<C>/rasgos_sep.npz
                     (venv-ai: necesita oficiales.py para decodificar el ATM; la separación va en subproceso a la GPU)
  2. afinar <inst> <pasos> <sufijo> [--dir PESO]
                  -> parte del modelo elegido y lo ajusta mezclando ejemplos limpios y separados. Con --dir añade una
                     pérdida de DIRECCIÓN: entre notas seguidas, el botón tiene que subir / bajar / repetirse como en la
                     oficial (posición esperada = media de los carriles ponderada por su probabilidad). Se guarda el paso
                     con mejor F1 Experto en las 12 reservadas SEPARADAS con RoFormer (como en el importador).
                     Va en GPU si torch la ve (Python de M:\\Zluda); si no, CPU.
  3. Evaluación final, la de siempre: MODELO_SUFIJO=<sufijo> comparar_separadores / medir_contorno (roformer_sw).

Criterio (plan, 2026-11-25): solo se adopta si la guitarra gana >= 3 puntos de F1 Experto en las 12 reservadas.
"""
import os, sys, json, time, random
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if os.environ.get("RBU_GPU_PACK"):                         # torch de GPU (gpu_pack.py) delante del de CPU:
    sys.path.insert(0, os.environ["RBU_GPU_PACK"])         # RBU_GPU_PACK=tools\gpu\gfx1031 venv-ai\...python.exe ...
import transcriptor as T

DIRS = os.path.join(os.path.dirname(HERE), "datos", "separadores")
INSTR = ["drums", "bass", "guitar", "vocals"]


def elegir_entreno(n):
    tr = T.reparto(T.lista_canciones())[0]
    if n >= len(tr): return tr
    paso = len(tr) / n
    return [tr[int(i * paso)] for i in range(n)]


def rasgos_de(d):
    """carpeta con drums/bass/guitar/vocals.wav (24 kHz mono) -> dict de rasgos como rasgos.npz."""
    import soundfile as sf, oficiales as O
    R = {}
    for k in INSTR:
        y, sr = sf.read(os.path.join(d, k + ".wav"), dtype="float32")
        assert sr == O.SR
        R[k] = O.mel(y).astype(np.float16)
        if k in T.CON_TONO: R[k + "_tono"] = O.tono(y).astype(np.float16)
    return R


def preparar(n):
    import comparar_separadores as CS, oficiales as O
    cs = O.canciones()
    for i, c in enumerate(elegir_entreno(n)):
        dst = os.path.join(T.DATOS, c, "rasgos_sep.npz")
        if os.path.exists(dst):
            print(f"{i + 1}/{n} {c}: ya está", flush=True); continue
        t0 = time.time()
        CS.mezcla(c, cs[c])
        s = CS.separar("roformer_gpu", c)
        R = rasgos_de(os.path.join(DIRS, c, "roformer_gpu"))
        np.savez_compressed(dst, **R)
        import shutil
        shutil.rmtree(os.path.join(DIRS, c), ignore_errors=True)    # mezcla + pistas (~100 MB): con los rasgos basta
        print(f"{i + 1}/{n} {c}: separada en {s:.0f} s, total {time.time() - t0:.0f} s", flush=True)


def reservadas_sep(inst):
    """rasgos de las 12 reservadas separadas con RoFormer (CPU, 2026-11-25), en caché."""
    out = []
    for n in T.reparto(T.lista_canciones())[1]:
        d = os.path.join(DIRS, n, "roformer_sw"); f = os.path.join(d, "rasgos.npz")
        if not os.path.exists(f):
            np.savez_compressed(f, **rasgos_de(d))
        R = np.load(f)
        c = T.Cancion(n, inst)
        x = R[inst].astype(np.float32)
        if inst in T.CON_TONO: x = np.concatenate([x, R[inst + "_tono"].astype(np.float32)], 0)
        n_ = min(x.shape[1], c.T)
        out.append((c, x[:, :n_]))
    return out


# ------------------------------------------------------------------------------------------ ajuste fino
PSEP = float(os.environ.get("PSEP", "0.6"))     # proporción de ejemplos con audio separado


def ejemplo(c):
    t0 = random.randint(0, max(0, c.T - T.SEG)); sl = slice(t0, t0 + T.SEG)
    if getattr(c, "Xs", None) is None or random.random() > PSEP:
        return (*T.ejemplo(c, t0=t0), t0)
    g = 10 ** random.uniform(-1, 1)
    x = T.log(T.lin(c.Xs[:, sl]) * g)
    if T.V2: x = T.tapar(x, 12)
    parts = [x]
    if c.Xts is not None:
        xt = T.log(T.lin(c.Xts[:, sl], 1000) * g, 1000)
        if T.V2: xt = T.tapar(xt, 8)
        parts.append(xt.astype(np.float32))
    return T.pad(np.concatenate(parts, 0)), T.pad(c.Y[:, :, sl].reshape(4 * T.NOUT, -1)), t0


MARGEN = 0.25


def perdida_dir(out, notas_lote, dev):
    """notas_lote[b][d] = [(cuadro, posición)] dentro del ejemplo. Pares seguidos (≤ 1 s)."""
    import torch
    B, _, TT = out.shape
    o = out.view(B, 4, T.NOUT, TT)
    tot, n = 0.0, 0
    for b in range(B):
        for d in range(4):
            ns = notas_lote[b][d]
            if len(ns) < 2: continue
            fr = torch.tensor([f for f, _ in ns], device=dev)
            p = torch.softmax(o[b, d, 1:5][:, fr], 0)                 # (4, n)
            e = (p * torch.arange(4.0, device=dev)[:, None]).sum(0)
            ps = torch.tensor([q for _, q in ns], device=dev)
            ok = (fr[1:] - fr[:-1]) <= 100
            if not ok.any(): continue
            de, dp = (e[1:] - e[:-1])[ok], (ps[1:] - ps[:-1])[ok]
            s = torch.sign(dp)
            # con MARGEN (2.ª versión): sube/baja = moverse al menos MARGEN en esa dirección; repite = quedarse a menos
            # de MARGEN. La 1.ª (cuadrado de «repite») premiaba no decidir: posición esperada plana (dirección 45 %)
            sp = torch.nn.functional.softplus
            l = torch.where(s != 0, sp(-8 * (s * de - MARGEN)), sp(8 * (de.abs() - MARGEN)))
            tot = tot + l.sum(); n += int(ok.sum())
    return tot / max(1, n)


def notas_en(c, t0):
    res = []
    for d in range(4):
        ns = []
        for g in c.gemas[d]:
            f = int(round(g[0] / 10)) + c.lag - t0
            if 0 <= f < T.SEG:
                ln = g[4] & 15
                ns.append((f, float(np.mean([i for i in range(4) if ln >> i & 1])) if ln else 0.0))
        res.append(ns)
    return res


def evaluar_sep(net, st, V, inst, dev):
    import torch
    net.eval(); f1s, dirs = [], [0, 0]
    with torch.no_grad():
        for c, x in V:
            X = T.normalizar(x, st)
            P = np.zeros((T.nout_de(inst), X.shape[1]), np.float32)
            for a in range(0, X.shape[1], 6000):
                lo, hi = max(0, a - 500), min(X.shape[1], a + 6500)
                p = torch.sigmoid(net(torch.tensor(X[None, :, lo:hi], device=dev))).cpu().numpy()[0]
                w = min(6000, X.shape[1] - a); P[:, a:a + w] = p[:, a - lo:a - lo + w]
            pr, rc, _, _ = T.comparar(T.notas(P, inst, 3), c.gemas[3], c.lag)
            f1s.append(2 * pr * rc / max(1e-9, pr + rc))
            o = P[3 * T.NOUT:4 * T.NOUT]; g = c.gemas[3]
            fr = [min(o.shape[1] - 2, int(round(q[0] / 10)) + c.lag) for q in g]
            L = np.array([o[1:5, max(0, f - 1):f + 2].max(1) for f in fr])
            es = (L / L.sum(1, keepdims=True)) @ np.arange(4)
            for i in range(1, len(g)):
                if g[i][0] - g[i - 1][0] > 1000: continue
                ln0, ln1 = g[i - 1][4] & 15, g[i][4] & 15
                dl = np.mean([k for k in range(4) if ln1 >> k & 1]) - np.mean([k for k in range(4) if ln0 >> k & 1])
                if dl == 0: continue
                dirs[1] += 1; de = es[i] - es[i - 1]
                dirs[0] += (de > 0.05 and dl > 0) or (de < -0.05 and dl < 0)
    return float(np.mean(f1s)), dirs[0] / max(1, dirs[1])


def afinar(inst, pasos, sufijo, peso_dir=0.0, lote=8, lr=float(os.environ.get("LR", "5e-4"))):
    import torch
    dev = "cuda" if torch.cuda.is_available() and os.environ.get("CPU") != "1" else "cpu"
    torch.backends.cudnn.enabled = False                  # MIOpen falla en BatchNorm con la RX 6700 XT (gfx1031)
    random.seed(0); np.random.seed(0); torch.manual_seed(0)
    tr, va = T.reparto(T.lista_canciones())
    t0 = time.time()
    C = []
    for n in tr:
        c = T.Cancion(n, inst); c.Xs = c.Xts = None
        f = os.path.join(T.DATOS, n, "rasgos_sep.npz")
        if os.path.exists(f):
            R = np.load(f); m = min(R[inst].shape[1], c.T)
            c.Xs = np.zeros_like(c.X); c.Xs[:, :m] = R[inst][:, :m]
            if inst in T.CON_TONO:
                c.Xts = np.zeros_like(c.Xt); c.Xts[:, :m] = R[inst + "_tono"][:, :m]
        C.append(c)
    V = reservadas_sep(inst)
    nsep = sum(c.Xs is not None for c in C)
    print(f"{inst}: {len(C)} de entrenamiento ({nsep} con audio separado, PSEP {PSEP}), {len(V)} reservadas separadas; "
          f"dispositivo {dev}; peso dirección {peso_dir} ({time.time() - t0:.0f} s cargando)", flush=True)
    os.environ.pop("SUFIJO", None)
    base = T.ruta_modelo(inst)
    d = torch.load(base, weights_only=False)
    net = T.red(T.nin_de(inst), T.nout_de(inst), drop=T.DROP); net.load_state_dict(d["estado"]); net.to(dev)
    st = {"mu": d["mu"], "sd": d["sd"]}
    f1, di = evaluar_sep(net, st, V, inst, dev)
    print(f"  punto de partida ({os.path.basename(base)}): F1 Experto {f1:.3f}  dirección {di:.1%}", flush=True)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=pasos, pct_start=0.1)
    bce = torch.nn.functional.binary_cross_entropy_with_logits
    pesos = [c.T for c in C]
    mejor = -1; hist = []
    os.environ["SUFIJO"] = sufijo
    congelar_bn = os.environ.get("BN_LIBRE") != "1"
    for paso in range(1, pasos + 1):
        net.train()
        if congelar_bn:          # BatchNorm con sus estadísticas de siempre: recalcularlas con lotes de 8 hunde el modelo
            for mod in net.modules():  # (medido: con lr ~0, F1 0,783 -> 0,692 en 250 pasos, en GPU y en CPU)
                if isinstance(mod, torch.nn.modules.batchnorm._BatchNorm): mod.eval()
        cs = random.choices(C, weights=pesos, k=lote)
        ej = [(c, ejemplo(c)) for c in cs]
        X = torch.tensor(np.stack([T.normalizar(r[0], st) for _, r in ej]), device=dev)
        Y = torch.tensor(np.stack([r[1] for _, r in ej]), device=dev)
        out = net(X)
        loss = perdida_gpu(out, Y, inst, bce, dev)
        if peso_dir > 0:
            loss = loss + peso_dir * perdida_dir(out, [notas_en(c, r[2]) for c, r in ej], dev)
        opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); sched.step()
        hist.append(loss.item())
        if paso % 250 == 0 or paso == pasos:
            f1, di = evaluar_sep(net, st, V, inst, dev)
            nota = f1 + (0.25 * di if peso_dir > 0 else 0)
            marca = ""
            if nota > mejor:
                mejor = nota; marca = "  <- guardado"
                net.cpu(); T.guardar(net, st, inst); net.to(dev)
            print(f"  paso {paso}/{pasos}  pérdida {np.mean(hist[-250:]):.4f}  F1 Experto {f1:.3f}  dirección {di:.1%}"
                  f"  ({time.time() - t0:.0f} s){marca}", flush=True)
    print(f"listo -> {T.ruta_modelo(inst)}")


def perdida_gpu(out, Y, inst, bce, dev):
    import torch
    B, _, TT = out.shape
    o = out.view(B, 4, T.NOUT, TT); y = Y.view(B, 4, T.NOUT, TT)
    l_on = bce(o[:, :, 0], y[:, :, 0], pos_weight=torch.tensor(6.0, device=dev))
    m = (y[:, :, 0] >= 1).float()
    l_ln = (bce(o[:, :, 1:5], y[:, :, 1:5], reduction="none").mean(2) * m).sum() / m.sum().clamp(min=1)
    l_su = bce(o[:, :, 5], y[:, :, 5], pos_weight=torch.tensor(2.0, device=dev)) if inst != "drums" else 0 * l_on
    return l_on + l_ln + 0.5 * l_su


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if cmd == "preparar":
        preparar(int(sys.argv[2]))
    elif cmd == "afinar":
        pd = float(sys.argv[sys.argv.index("--dir") + 1]) if "--dir" in sys.argv else 0.0
        afinar(sys.argv[2], int(sys.argv[3]), sys.argv[4], pd)
