"""Batería al estilo de Harmonix en RBU (referencia: AFTERLIFE, Avenged Sevenfold, DLC; comprobado con su pista de audio).

Lo que hace Harmonix (medido en Afterlife, Experto):
  - Botones de los EXTREMOS (rojo, azul) = bombo y platos: en el audio suenan graves / platos.
  - Botones del CENTRO (amarillo, verde) = caja y toms: suenan en medios.
  - Golpe fuerte = ACORDE, siempre una nota en cada mano:
        bombo + plato  -> R+Z   (tiempo 1, crash)
        caja  + plato  -> A+Z   (contratiempos de estrofa)
        bombo + caja/tom -> R+V
        caja  + tom    -> A+V   (raro)
  - Golpes sueltos: bombo R, caja A, tom V (el amarillo de RB -> A), plato Z. En lo rápido se alternan de mano
    cambiando a su pareja del otro lado (R<->Z, A<->V): dobles bombos Z R Z R, redobles V A V A.
Nunca R+A ni V+Z (misma mano). Así la mano derecha deja de cargar con todo (antes: bombo verde, platos azul).

Papeles: "K" bombo, "S" caja, "T" tom (con "Ty" = tom amarillo), "C" plato.
"""
R, A, V, Z = 1, 2, 4, 8
PAREJA = {R: Z, Z: R, A: V, V: A}
ALTERNA_MS = 125          # golpes sueltos más juntos que esto se reparten entre las dos manos
# Calibrado con las 98 oficiales (no solo Afterlife): por debajo de 125 ms Harmonix alterna el 91-99 % de las veces;
# entre 150 y 200 ms solo el 43-65 % (repite botón o mano a menudo). Con 200 la regla cambiaba el 11,9 % de las notas
# oficiales (hasta 47 % en una canción); con 125, el 0,9 %.


def mano(l):
    if l and not l & ~(R | A): return 0
    if l and not l & ~(V | Z): return 1
    return None           # acorde de dos manos


def carriles(papeles):
    """set de papeles de un instante -> carriles (sin alternar)."""
    K, S, C = "K" in papeles, "S" in papeles, "C" in papeles
    T = "T" in papeles or "Ty" in papeles
    if K and C: return R | Z
    if S and C: return A | Z
    if K and (S or T): return R | V
    if S and T: return A | V
    if T and C: return A | Z if "Ty" in papeles else V | R
    if K: return R
    if S: return A
    if T: return A if "Ty" in papeles and "T" not in papeles else V
    if C: return Z
    return 0


def alternar(golpes, ms_de):
    """golpes: [{"t", "lanes"}] ordenados. Los sueltos que caen rápido en la misma mano que el anterior pasan a su
    pareja del otro lado. Devuelve cuántos cambian."""
    n = 0
    for a, b in zip(golpes, golpes[1:]):
        if ms_de(b["t"]) - ms_de(a["t"]) >= ALTERNA_MS: continue
        if b["lanes"] in PAREJA and mano(a["lanes"]) is not None and mano(a["lanes"]) == mano(b["lanes"]):
            b["lanes"] = PAREJA[b["lanes"]]; n += 1
    return n


SEGUIDOS_MS = 400


def acordes_dos_manos(golpes, ms_de=None):
    """Acordes de una sola mano, como Harmonix (98 oficiales, batería Experto):
      - R+A casi nunca (51 de 101.537 notas) -> siempre R+V.
      - V+Z sí, pero SUELTO: el 87 % va aislado y casi nunca hay más de 2-3 seguidos. Se conserva el primero de cada
        racha (acordes de una mano a < SEGUIDOS_MS entre sí) y los demás pasan a R+Z (golpe fuerte de dos manos).
    Sin ms_de (sin tiempos) solo se arregla R+A. Devuelve cuántos cambian."""
    n = 0
    for g in golpes:
        if g["lanes"] == R | A: g["lanes"] = R | V; n += 1
    if ms_de is None: return n
    prev = None                                   # último acorde de una mano (ms)
    for g in golpes:
        if g["lanes"] != V | Z: continue
        m = ms_de(g["t"])
        if prev is not None and m - prev < SEGUIDOS_MS:
            g["lanes"] = R | Z; n += 1
        prev = m
    return n


# ---------------------------------------------------------------- desde un proyecto ya convertido con la regla vieja
# regla vieja (rbmid2rbu antes del 2026-11-24): bombo V, caja A, charles R (solo sin bombo ni caja), ride/plato/tom Z.
VIEJA = {V: "K", A: "S", R: "C", Z: "C"}


def desde_vieja(gemas, ms_de):
    """Convierte en el sitio la batería de un proyecto hecho con la regla vieja. Devuelve cuántas gemas cambian."""
    n = 0
    for g in gemas:
        pap = {VIEJA[b] for b in (R, A, V, Z) if g["lanes"] & b}
        nuevo = carriles(pap) or g["lanes"]
        if nuevo != g["lanes"]: n += 1
        g["lanes"] = nuevo
    alternar(gemas, ms_de)
    return n
