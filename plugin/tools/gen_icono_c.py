"""Genera los dos iconos «C» (anillo blanco y anillo amarillo) para la fuente IconsSM de RBU.

Parte de la textura real de la fuente (volcado de RAM del laboratorio): toma el anillo de la flecha de
descarga (U+0448, blanco) y de la de DLC nuevo (U+044A, amarillo), borra la flecha de dentro con el
color de relleno del círculo y dibuja una «C» con la paleta de la propia fuente (CLUT8).
Salida: plugin/icono_c.h (2 x 22x22 índices) y una vista previa ampliada.

Uso: python gen_icono_c.py <ram.bin> <salida_dir_preview>
"""
import os, struct, sys
from PIL import Image, ImageDraw, ImageFont

B = 0x08800000
TEX, CLUT, W, H = 0x098ffba0, 0x09903ba0, 128, 128
CELLS = {"blanco": (1, 87), "amarillo": (24, 1)}      # U+0448 y U+044A en la textura
N = 22

ram = open(sys.argv[1], "rb").read()
out_dir = sys.argv[2]
tex = ram[TEX - B:TEX - B + W * H]
pal = [tuple(ram[CLUT - B + i * 4: CLUT - B + i * 4 + 4]) for i in range(256)]


def sw(x, y):                       # desplazamiento en la textura «swizzled» (bloques de 16 B x 8 filas)
    return ((y // 8) * (W // 16) + x // 16) * 128 + (y % 8) * 16 + x % 16


def cell(x0, y0):
    return [[tex[sw(x0 + i, y0 + j)] for i in range(N)] for j in range(N)]


def rgba(i):
    return pal[i]


def nearest(c, cand):
    return min(cand, key=lambda k: sum((a - b) ** 2 * (3 if n == 3 else 1) for n, (a, b) in enumerate(zip(rgba(k), c))))


def hacer(nombre, x0, y0):
    g = cell(x0, y0)
    usados = sorted({v for fila in g for v in fila})
    cx = cy = (N - 1) / 2
    # color de relleno: el más frecuente cerca del centro pero fuera del dibujo (oscuro y opaco)
    oscuros = [v for v in usados if rgba(v)[3] > 200 and sum(rgba(v)[:3]) < 120]
    relleno = min(oscuros, key=lambda v: sum(rgba(v)[:3])) if oscuros else usados[0]
    # anillo: se conserva lo que está a radio >= R_IN; dentro se borra con el relleno
    R_IN = 7.6
    nuevo = [fila[:] for fila in g]
    for j in range(N):
        for i in range(N):
            if ((i - cx) ** 2 + (j - cy) ** 2) ** 0.5 < R_IN:
                nuevo[j][i] = relleno
    # «C» dibujada a 8x y reducida: cobertura -> mezcla entre relleno y el color claro del anillo
    claros = [v for v in usados if rgba(v)[3] > 200 and sum(rgba(v)[:3]) > 600]
    claro = max(claros, key=lambda v: sum(rgba(v)[:3])) if claros else 0
    if nombre == "amarillo":        # en el amarillo, la C en blanco como su flecha
        claro = max((v for v in range(256) if rgba(v)[3] > 200), key=lambda v: sum(rgba(v)[:3]))
    S = 8
    big = Image.new("L", (N * S, N * S), 0)
    d = ImageDraw.Draw(big)
    # C geométrica: arco grueso centrado, abierto a la derecha
    r_ext, grosor = 5.2 * S, 2.3 * S
    c0 = (cx + 0.5) * S
    caja = [c0 - r_ext, c0 - r_ext, c0 + r_ext, c0 + r_ext]
    d.arc(caja, start=45, end=315, fill=255, width=int(grosor))
    small = big.resize((N, N), Image.LANCZOS)
    cr, ca = rgba(relleno), rgba(claro)
    cand = [v for v in range(256) if rgba(v)[3] > 200]
    for j in range(N):
        for i in range(N):
            cov = small.getpixel((i, j)) / 255
            if cov < 0.08 or ((i - cx) ** 2 + (j - cy) ** 2) ** 0.5 >= R_IN:
                continue
            mix = tuple(round(cr[k] * (1 - cov) + ca[k] * cov) for k in range(4))
            nuevo[j][i] = nearest(mix, cand)
    return g, nuevo


res = {}
for nombre, (x0, y0) in CELLS.items():
    orig, nuevo = hacer(nombre, x0, y0)
    res[nombre] = nuevo
    im = Image.new("RGBA", (N * 2 + 2, N))
    for j in range(N):
        for i in range(N):
            im.putpixel((i, j), rgba(orig[j][i]))
            im.putpixel((N + 2 + i, j), rgba(nuevo[j][i]))
    fondo = Image.new("RGBA", im.size, (40, 60, 70, 255))
    fondo.alpha_composite(im)
    fondo.resize((im.width * 12, im.height * 12), Image.NEAREST).save(os.path.join(out_dir, f"icono_c_{nombre}.png"))

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "icono_c.h"), "w", encoding="utf-8") as f:
    f.write("// Generado por tools/gen_icono_c.py: iconos «C» 22x22 (índices CLUT8 de la fuente IconsSM)\n")
    for nombre, g in res.items():
        f.write(f"static const unsigned char ICONO_C_{nombre.upper()}[22 * 22] = {{\n")
        for fila in g:
            f.write("    " + ", ".join(str(v) for v in fila) + ",\n")
        f.write("};\n")
    # huella de la celda original de la flecha blanca (para comprobar que la textura es la esperada)
    orig = cell(1, 87)
    s = 0
    for fila in orig:
        for v in fila:
            s = (s * 31 + v) & 0xFFFFFFFF
    f.write(f"#define ICONO_HUELLA_0448 0x{s:08x}u\n")
print("ok")
