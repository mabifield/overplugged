"""BOTONES: segundo modelo, a nivel de NOTA, que decide QUÉ botón (el transcriptor decide CUÁNDO hay nota). 2026-12-02.

Entrada por nota: espectro tras el ataque, correlación del espectro de semitonos con las 4 notas anteriores (desplazamiento
-12..12 = ¿sube, baja, igual?) y tiempos entre notas. BiGRU -> 3 clases de dirección (baja/igual/sube) + botón + acorde.
Decodifica con Viterbi: botón + w * dirección.

  python botones.py entrenar guitar|bass|vocals [épocas]
Época y peso se eligen con 12 canciones INTERNAS; las 12 reservadas solo se miran al final, con audio separado (RoFormer).
"""
import os, sys, random, time, pickle
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import transcriptor as T


def vec(X, Xt, fr):
    n = len(fr); Tt = Xt.shape[1]
    tono = np.zeros((n, 72), np.float32); mel = np.zeros((n, 96), np.float32); antes = np.zeros((n, 72), np.float32)
    for i, f in enumerate(fr):
        f = min(max(0, f), Tt - 6)
        fin = min(Tt, f + 12, max(f + 4, fr[i + 1] - 1) if i + 1 < n else Tt)
        tono[i] = Xt[:, f + 1:max(f + 2, fin)].mean(1); mel[i] = X[:, f:f + 5].mean(1)
        if f > 5: antes[i] = Xt[:, f - 4:f - 1].mean(1)
    return tono, mel, antes


def centrar(a):
    a = a - a.mean(1, keepdims=True); return a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-6)


def xcorr(A, B, S=12):
    out = np.zeros((len(A), 2 * S + 1), np.float32)
    for s in range(-S, S + 1):                     # s > 0: A está s semitonos por encima de B
        lo, hi = max(0, s), min(72, 72 + s)
        out[:, s + S] = (A[:, lo:hi] * B[:, lo - s:hi - s]).sum(1)
    return out


def rasgos(X, Xt, fr, ms, d):
    tono, mel, antes = vec(X, Xt, fr); n = len(fr)
    tn = centrar(tono); nov = centrar(np.maximum(0, tono - .7 * antes)); ml = centrar(mel)
    parts = [tn * 4, ml * 4]
    for k in (1, 2, 3, 4):
        for M in (tn, nov):
            B = np.zeros_like(M); B[k:] = M[:-k]
            parts.append(xcorr(M, B) * 2)
        Bm = np.zeros_like(ml); Bm[k:] = ml[:-k]
        parts.append((ml * Bm).sum(1, keepdims=True))
    cent = (tono ** 2 @ np.arange(72)) / ((tono ** 2).sum(1) + 1e-6)
    cm = (mel ** 2 @ np.arange(96)) / ((mel ** 2).sum(1) + 1e-6)
    ms = np.asarray(ms, float); dt = np.diff(ms, prepend=ms[0] - 2000, append=ms[-1] + 2000)
    lt = np.log2(np.clip(dt, 40, 4000) / 200)
    parts.append(np.stack([np.diff(cent, prepend=cent[0]) / 5, np.diff(cm, prepend=cm[0]) / 5, lt[:-1], lt[1:],
                           np.full(n, d - 2.5), np.log(tono.sum(1) + 1e-3) / 3], 1))
    return np.concatenate(parts, 1).astype(np.float32)


def pos(l): return float(np.mean([i for i in range(4) if l >> i & 1]))


def ejemplo(c, X, Xt, d):
    m = min(X.shape[1], Xt.shape[1]) - 8
    X, Xt = X[:, :m + 8], Xt[:, :m + 8]
    g = [q for q in c.gemas[d] if q[4] & 15 and 0 <= int(round(q[0] / 10)) + c.lag < m]
    if len(g) < 20: return None
    fr = [int(round(q[0] / 10)) + c.lag for q in g]; ms = [q[0] for q in g]
    L = np.array([[q[4] >> i & 1 for i in range(4)] for q in g], np.float32)
    p = np.array([pos(q[4] & 15) for q in g])
    return {"x": rasgos(X, Xt, fr, ms, d), "L": L, "dir": np.concatenate([[1], np.sign(np.diff(p)).astype(int) + 1]),
            "ok": np.concatenate([[False], np.diff(ms) <= 1000])}


def datos(inst):
    tr, va = T.reparto(T.lista_canciones()); interno = [c for i, c in enumerate(tr) if i % 7 == 3]
    f = os.path.join(os.path.dirname(HERE), "datos", f"botones_{inst}.pkl")
    if os.path.exists(f): return pickle.load(open(f, "rb"))
    R = {"tr": [], "int": [], "res": []}
    for n in tr:
        c = T.Cancion(n, inst); S = np.load(os.path.join(T.DATOS, n, "rasgos_sep.npz"))
        for tipo, X, Xt in (("sep", S[inst], S[inst + "_tono"]), ("lim", c.X, c.Xt)):
            if n in interno and tipo == "lim": continue
            for d in ((3,) if n in interno else (3, 2)):
                e = ejemplo(c, X.astype(np.float32), Xt.astype(np.float32), d)
                if e: R["int" if n in interno else "tr"].append(e)
    import entrenar_separado as E
    for c, x in E.reservadas_sep(inst):
        e = ejemplo(c, x[:96], x[96:], 3)
        if e: R["res"].append(e)
    pickle.dump(R, open(f, "wb")); return R


def modelo(nin, h=96):
    import torch.nn as nn

    class M(nn.Module):
        def __init__(s):
            super().__init__(); s.ent = nn.Sequential(nn.Linear(nin, h), nn.ReLU(), nn.Dropout(.4))
            s.g = nn.GRU(h, h, 2, batch_first=True, bidirectional=True, dropout=.4)
            s.sal = nn.Linear(2 * h, 8); s.dr = nn.Dropout(.4)

        def forward(s, x): return s.sal(s.dr(s.g(s.ent(x))[0]))
    return M()


def logsm(a):
    a = a - a.max(-1, keepdims=True); return a - np.log(np.exp(a).sum(-1, keepdims=True))


SGN = np.sign(np.arange(4)[None] - np.arange(4)[:, None]) + 1          # SGN[a, b] = dirección de a -> b


def viterbi(o, ok, w):
    """o (n, 8) -> botón 0..3 por nota"""
    D, B = logsm(o[:, :3]), logsm(o[:, 3:7]); n = len(o); V = B[0].copy(); bk = np.zeros((n, 4), int)
    for i in range(1, n):
        M = V[:, None] + (w * D[i][SGN] if ok[i] else 0); bk[i] = M.argmax(0); V = M.max(0) + B[i]
    r = [int(V.argmax())]
    for i in range(n - 1, 0, -1): r.append(int(bk[i][r[-1]]))
    return np.array(r[::-1])


def medidas(conf, bt, bn):
    return {"dir3": np.trace(conf) / conf.sum(), "mueve_bien": (conf[0, 0] + conf[2, 2]) / (conf[0].sum() + conf[2].sum()),
            "opuesta": (conf[0, 2] + conf[2, 0]) / (conf[0].sum() + conf[2].sum()),
            "media_por_clase": float(np.mean(np.diag(conf) / conf.sum(1))), "comparte_boton": bt / bn, "conf": conf}


def medir(net, E, w, st):
    import torch
    net.eval(); bt = bn = 0; conf = np.zeros((3, 3), int)
    with torch.no_grad():
        for e in E:
            o = net(torch.tensor((e["x"] - st[0]) / st[1]).float()[None]).numpy()[0]; v = viterbi(o, e["ok"], w)
            dp = np.concatenate([[1], np.sign(np.diff(v)).astype(int) + 1]); k = e["ok"]
            np.add.at(conf, (e["dir"][k], dp[k]), 1)
            bt += e["L"][np.arange(len(v)), v].sum(); bn += len(v)
    return medidas(conf, bt, bn)


def fmt(m): return "  ".join(f"{k} {v:.1%}" for k, v in m.items() if k != "conf")


def referencia(inst):
    """el transcriptor actual sobre las mismas notas oficiales (su mejor botón en cada ataque)"""
    import entrenar_separado as E
    conf = np.zeros((3, 3), int); bt = bn = 0
    for c, x in E.reservadas_sep(inst):
        o = T.predecir(inst, x)[3 * T.NOUT:]
        g = [q for q in c.gemas[3] if q[4] & 15 and 0 <= int(round(q[0] / 10)) + c.lag < x.shape[1] - 8]
        v = np.array([o[1:5, max(0, f - 1):f + 2].max(1).argmax() for f in (int(round(q[0] / 10)) + c.lag for q in g)])
        p = np.array([pos(q[4] & 15) for q in g]); k = np.diff([q[0] for q in g]) <= 1000
        np.add.at(conf, (np.sign(np.diff(p)).astype(int)[k] + 1, np.sign(np.diff(v))[k] + 1), 1)
        bt += sum(g[i][4] >> v[i] & 1 for i in range(len(g))); bn += len(g)
    return medidas(conf, bt, bn)


def entrenar(inst, epocas=40):
    import torch, torch.nn.functional as F
    torch.set_num_threads(6); random.seed(0); np.random.seed(0); torch.manual_seed(0); t0 = time.time()
    R = datos(inst); X = np.concatenate([e["x"] for e in R["tr"]]); st = (X.mean(0), X.std(0) + 1e-2)
    c = np.bincount(np.concatenate([e["dir"][e["ok"]] for e in R["res"]]), minlength=3)
    print(inst, {k: len(v) for k, v in R.items()}, X.shape, f"{time.time() - t0:.0f}s; reservadas baja/igual/sube", np.round(c / c.sum(), 3), flush=True)
    r = referencia(inst); print("REFERENCIA transcriptor:", fmt(r)); print(r["conf"], flush=True)
    net = modelo(X.shape[1]); opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-2); mejor = -1; SEQ = 128
    cosa = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epocas)
    ruta = os.path.join(T.MODELOS, f"botones_{inst}_prueba.pt")
    for ep in range(epocas):
        net.train(); ls = []
        tz = [(e, a) for e in R["tr"] for a in range(random.randint(0, SEQ // 2), max(1, len(e["x"]) - 20), SEQ)]
        tz = [(e, a) for e, a in tz if a < len(e["x"])]
        random.shuffle(tz)
        for i in range(0, len(tz), 16):
            B = [[], [], [], [], []]
            for e, a in tz[i:i + 16]:
                q = slice(a, a + SEQ); m = len(e["x"][q])
                for lst, z in zip(B, ((e["x"][q] - st[0]) / st[1], e["dir"][q], e["L"][q], e["ok"][q], np.ones(m, bool))):
                    lst.append(np.pad(z, [(0, SEQ - m)] + [(0, 0)] * (z.ndim - 1)))
            x, d, L, k, m = (torch.tensor(np.stack(z)) for z in B)
            o = net(x.float()); l = F.cross_entropy(o[..., :3][k], d[k].long())
            tgt = L / L.sum(-1, keepdim=True).clamp(min=1)
            l = l + F.cross_entropy(o[..., 3:7][m], tgt[m].float())
            l = l + .5 * F.binary_cross_entropy_with_logits(o[..., 7][m], (L.sum(-1) > 1).float()[m])
            opt.zero_grad(); l.backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); ls.append(l.item())
        cosa.step()
        rs = {w: medir(net, R["int"], w, st) for w in (0, .5, 1, 2)}
        w = max(rs, key=lambda q: rs[q]["dir3"]); s = rs[w]["dir3"]; mk = ""
        if s > mejor:
            mejor = s; mk = " <-"; torch.save({"estado": net.state_dict(), "st": st, "w": w, "nin": X.shape[1]}, ruta)
        print(f"ep {ep} pérdida {np.mean(ls):.3f} w={w} {fmt(rs[w])} {time.time() - t0:.0f}s{mk}", flush=True)
    d = torch.load(ruta, weights_only=False); net.load_state_dict(d["estado"])
    for w in sorted({0, 1, d["w"]}):
        m = medir(net, R["res"], w, st); print(f"RESERVADAS w={w}{' (elegido)' if w == d['w'] else ''}", fmt(m)); print(m["conf"])


# ------------------------------------------------------------------------------------------ uso
ACTIVO = os.environ.get("BOTONES", "1") == "1"
_M = {}


def cargar(inst):
    if inst not in _M:
        f = os.path.join(T.MODELOS, f"botones_{inst}.pt")
        if not os.path.exists(f): _M[inst] = None
        else:
            import torch
            d = torch.load(f, weights_only=False, map_location="cpu")
            net = modelo(d["nin"]); net.load_state_dict(d["estado"]); net.eval(); _M[inst] = (net, d["st"], d["w"])
    return _M[inst]


def aplicar(inst, X, gemas, ms_de, d):
    """Cambia en el sitio el botón de las gemas (ordenadas) según el modelo. X (168, T) = rasgos del transcriptor."""
    if not ACTIVO or inst not in T.CON_TONO or len(gemas) < 4: return 0
    M = cargar(inst)
    if M is None: return 0
    import torch
    net, st, w = M; Xa = X.astype(np.float32); Xa = np.pad(Xa, ((0, 0), (0, 12)))
    ms = [ms_de(g["t"]) for g in gemas]; fr = [min(X.shape[1], max(0, int(round(m / 10)))) for m in ms]
    x = (rasgos(Xa[:96], Xa[96:], fr, ms, max(2, d)) - st[0]) / st[1]
    with torch.no_grad(): o = net(torch.tensor(x).float()[None]).numpy()[0]
    v = viterbi(o, np.concatenate([[False], np.diff(ms) <= 1000]), w); n = 0
    for g, b in zip(gemas, v):
        b = int(b); L = 1 << b
        if bin(g["lanes"]).count("1") > 1:              # acorde: sigue siendo acorde, con una nota en cada mano
            otra = [k for k in ((2, 3) if b < 2 else (0, 1))]
            k = next((k for k in otra if g["lanes"] >> k & 1), otra[0] if b >= 2 else otra[1]); L |= 1 << k
        n += L != g["lanes"]; g["lanes"] = L
    return n


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    entrenar(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 40)
