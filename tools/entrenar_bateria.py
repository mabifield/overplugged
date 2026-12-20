"""Entrena el modelo de BATERÍA del generador por IA con charts reales (pista separada + partitura hecha a mano).

Para cada golpe que detecta el generador saca rasgos del sonido (bandas, cuánto dura, brillo) y aprende qué carriles
puso el autor del chart en ese golpe (o si no puso nota). Red neuronal pequeña (torch) -> pesos en numpy
(modelos/bateria.npz), para usarla en el editor sin cargar torch.

Uso: venv-ai\\Scripts\\python.exe entrenar_bateria.py            (entrena con todas y valida cruzando canciones)
"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ia_generar as G, proyecto as P
from ia_tramo import Mapa

BUILD = os.path.dirname(HERE)   # customs/ (carpetas Z<NOMBRE>)
CANCIONES = [  # (carpeta, proyecto con la batería hecha a mano)
    ("ZKICKSTART", os.path.join(BUILD, "ZKICKSTART", "historial", "proyecto_20261123_154300.json")),   # Harmonix
    ("ZWELCOMETOTHEFAMILY", os.path.join(BUILD, "ZWELCOMETOTHEFAMILY", "proyecto.json")),               # fan chart
]
OUT = os.path.join(HERE, "modelos", "bateria.npz")


def datos(nombre, pj_path):
    pj = json.load(open(pj_path, encoding="utf-8")); mp = Mapa(P.mapa_tiempo(pj))
    D = G.cargar(os.path.join(BUILD, nombre, "wav", "drums.wav"))
    ev = G.eventos_bateria(D, 0, D["n"] - 30)
    X = G.rasgos_bateria(D, [e["i"] for e in ev])
    gt = pj["niveles"][3]["drums"]["gemas"]
    gm = np.array([mp.ms_de(g["t"]) for g in gt])
    Y = np.zeros((len(ev), 5), np.float32)   # 4 carriles + «es nota»
    for k, e in enumerate(ev):
        ms = e["i"] * 10
        j = int(np.argmin(np.abs(gm - ms)))
        if abs(gm[j] - ms) <= 50:
            l = gt[j]["lanes"]
            Y[k, :4] = [(l >> b) & 1 for b in range(4)]; Y[k, 4] = 1
    return X, Y


def entrenar(X, Y, epocas=300, semilla=0):
    import torch
    torch.manual_seed(semilla)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Xt = torch.tensor((X - mu) / sd, dtype=torch.float32); Yt = torch.tensor(Y)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 48), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                              torch.nn.Linear(48, 48), torch.nn.ReLU(), torch.nn.Linear(48, 5))
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=1e-4)
    peso = torch.tensor([1, 1, 1, 1, 1.0])
    for ep in range(epocas):
        net.train(); opt.zero_grad()
        out = net(Xt)
        m = Yt[:, 4:5]                                   # carriles solo cuentan donde hay nota
        loss = torch.nn.functional.binary_cross_entropy_with_logits(out[:, 4], Yt[:, 4]) + \
            (torch.nn.functional.binary_cross_entropy_with_logits(out[:, :4], Yt[:, :4], reduction="none") * m).sum() / m.sum().clamp(min=1)
        loss.backward(); opt.step()
    net.eval()
    L = [l for l in net if isinstance(l, torch.nn.Linear)]
    return {"mu": mu, "sd": sd, **{f"W{i}": l.weight.detach().numpy().T for i, l in enumerate(L)},
            **{f"b{i}": l.bias.detach().numpy() for i, l in enumerate(L)}}


def evaluar(M, X, Y):
    p = G.mlp(M, X)
    nota = p[:, 4] > 0.5
    lanes = G.lanes_de_prob(p)
    yl = (Y[:, :4] * [1, 2, 4, 8]).sum(1).astype(int)
    tp = (nota & (Y[:, 4] > 0)).sum()
    prec = tp / max(1, nota.sum()); rec = tp / max(1, (Y[:, 4] > 0).sum())
    m = nota & (Y[:, 4] > 0)
    igual = (lanes[m] == yl[m]).mean() if m.any() else 0
    comparte = ((lanes[m] & yl[m]) > 0).mean() if m.any() else 0
    return f"precisión {prec:.0%}  cobertura {rec:.0%}  carril igual {igual:.0%}  comparte {comparte:.0%}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    DS = {n: datos(n, p) for n, p in CANCIONES}
    for n, (X, Y) in DS.items():
        print(f"{n}: {len(X)} golpes detectados, {int(Y[:, 4].sum())} con nota")
    # validación cruzada: entrenar con una, probar con la otra
    nombres = list(DS)
    for test in nombres:
        tr = [k for k in nombres if k != test]
        X = np.concatenate([DS[k][0] for k in tr]); Y = np.concatenate([DS[k][1] for k in tr])
        M = entrenar(X, Y)
        print(f"  entrenada sin {test:22s} -> en {test}: {evaluar(M, *DS[test])}")
    X = np.concatenate([DS[k][0] for k in nombres]); Y = np.concatenate([DS[k][1] for k in nombres])
    M = entrenar(X, Y)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    np.savez(OUT, **M)
    print("modelo final (todas):", evaluar(M, X, Y), "->", OUT)
