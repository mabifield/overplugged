"""Solos de las canciones oficiales: registros <ffiii> (ms inicio, ms duración, tick, ticks, nº de notas) en
BEATMATCH.STR; el instrumento y la dificultad salen de cuántas gemas de cada pista caen dentro.
-> datos/oficiales_solos.json {canción: [{inst, ms0, ms1}]} (Experto)."""
import os, sys, json, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import oficiales as O

def extraer():
    c = O.canciones(); out = {}
    for n, info in sorted(c.items()):
        f = os.path.join(O.SALIDA, n, "partitura.json")
        if not os.path.exists(f): continue
        p = json.load(open(f)); b = open(info["chart"], "rb").read()
        ticks = {}
        for inst in ("drums", "bass", "guitar", "vocals"):
            for lv in range(4):
                for x in p["gemas"][inst][lv]: ticks[x[1]] = x[0]
        grupos = {}
        for off in range(0, len(b) - 20, 4):
            s_, d, t, dt, k = struct.unpack_from("<ffiii", b, off)
            if t in ticks and abs(ticks[t] - s_) < 2 and 3000 < d < 300000 and 0 < dt < 600000 and 1 <= k <= 3000:
                grupos.setdefault((round(s_), round(d), t, dt), []).append((off, k))
        sol = []
        for (s_, d, t, dt), occ in grupos.items():
            if len(occ) < 3: continue
            ks = [k for _, k in sorted(occ) if k >= 3]          # hay copias con k = 1 (otras estructuras)
            if len(ks) < 3: continue
            mejor = None
            for inst in ("drums", "bass", "guitar", "vocals"):
                cn = [sum(1 for x in p["gemas"][inst][lv] if t <= x[1] <= t + dt) for lv in range(4)]
                err = sum(min(abs(k - c_) for c_ in cn) for k in ks) / max(1, sum(ks))
                if mejor is None or err < mejor[0]: mejor = (err, inst)
            if mejor[0] <= 0.05:
                sol.append({"inst": mejor[1], "ms0": s_, "ms1": s_ + d})
        out[n] = sorted(sol, key=lambda e: e["ms0"])
        print(n, [(e["inst"], e["ms0"] // 1000, e["ms1"] // 1000) for e in out[n]], flush=True)
    json.dump(out, open(os.path.join(os.path.dirname(HERE), "datos", "oficiales_solos.json"), "w"), indent=0)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); extraer()
