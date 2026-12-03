"""
esquematico.py - Dibuja los esquemas de los dos circuitos de acondicionamiento que se
montan en Proteus: canal PDT-103 (figuras/esquematico_acondicionamiento.png) y antialias
del canal VT-101 (figuras/esquematico_antialias_VT101.png)
Uso: python proteus/esquematico.py
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

fig, ax = plt.subplots(figsize=(10, 4.6))
ax.set_aspect("equal"); ax.axis("off")


def fuente_v(x, y0, y1, lab):
    ym = (y0 + y1) / 2
    w((x, y0), (x, ym - 0.4)); w((x, ym + 0.4), (x, y1))
    ax.add_patch(plt.Circle((x, ym), 0.4, fill=False, lw=1.3))
    t = np.linspace(-0.25, 0.25, 40); ax.plot(x + t, ym + 0.1 * np.sin(t * 25), color="k", lw=0.9)
    ax.text(x - 0.55, ym, lab, ha="right", va="center", fontsize=8)
K = dict(color="k", lw=1.3)


def w(*pts):
    xs, ys = zip(*pts); ax.plot(xs, ys, **K)


def nodo(x, y):
    ax.plot(x, y, "o", color="k", ms=4)


def res_h(x0, x1, y, lab):
    n = 6; xs = np.linspace(x0 + 0.15, x1 - 0.15, 2 * n + 1)
    ys = [y] + [y + (0.15 if i % 2 else -0.15) for i in range(1, 2 * n)] + [y]
    w((x0, y), (x0 + 0.15, y)); ax.plot(xs, ys, **K); w((x1 - 0.15, y), (x1, y))
    ax.text((x0 + x1) / 2, y + 0.3, lab, ha="center", fontsize=8)


def res_v(x, y0, y1, lab):
    n = 6; ys = np.linspace(y0 + 0.15, y1 - 0.15, 2 * n + 1)
    xs = [x] + [x + (0.15 if i % 2 else -0.15) for i in range(1, 2 * n)] + [x]
    w((x, y0), (x, y0 + 0.15)); ax.plot(xs, ys, **K); w((x, y1 - 0.15), (x, y1))
    ax.text(x + 0.3, (y0 + y1) / 2, lab, va="center", fontsize=8)


def cap_v(x, y0, y1, lab):
    ym = (y0 + y1) / 2
    w((x, y0), (x, ym - 0.08)); w((x - 0.3, ym - 0.08), (x + 0.3, ym - 0.08))
    w((x - 0.3, ym + 0.08), (x + 0.3, ym + 0.08)); w((x, ym + 0.08), (x, y1))
    ax.text(x + 0.38, ym, lab, va="center", fontsize=8)


def fuente_i(x, y0, y1, lab, ac=False):
    ym = (y0 + y1) / 2
    w((x, y0), (x, ym - 0.4)); w((x, ym + 0.4), (x, y1))
    ax.add_patch(plt.Circle((x, ym), 0.4, fill=False, lw=1.3))
    ax.annotate("", xy=(x, ym + 0.28), xytext=(x, ym - 0.28), arrowprops=dict(arrowstyle="-|>", lw=1.1))
    if ac:
        t = np.linspace(-0.25, 0.25, 40); ax.plot(x + 0.55 + t * 0.6, ym + 0.08 * np.sin(t * 25), color="k", lw=0.9)
    ax.text(x - 0.55, ym, lab, ha="right", va="center", fontsize=8)


def opamp(x, y, lab):
    ax.add_patch(plt.Polygon([(x, y - 0.8), (x, y + 0.8), (x + 1.5, y)], fill=False, lw=1.3))
    ax.text(x + 0.12, y - 0.42, "+", fontsize=9, va="center"); ax.text(x + 0.14, y + 0.4, "−", fontsize=10, va="center")
    ax.text(x + 0.5, y - 1.05, lab, fontsize=8, ha="center")


def tierra(x, y):
    w((x, y), (x, y - 0.2))
    for i, a in enumerate((0.3, 0.2, 0.1)):
        w((x - a, y - 0.2 - 0.09 * i), (x + a, y - 0.2 - 0.09 * i))


# lazo 4-20 mA y shunt
fuente_i(1.0, 0, 3, "I_DC\n4-20 mA\n(9,12 mA)")
fuente_i(3.0, 0, 3, "I_int\n0,4 mA\n60 Hz", ac=True)
res_v(4.6, 0, 3, "R_SH\n250 Ω\n0,1 %")
w((1, 3), (5.5, 3)); nodo(3, 3); nodo(4.6, 3)
ax.text(4.9, 3.15, "V_IN", fontsize=8, color="C0")
# seguidor U1A
opamp(5.5, 3.4, "U1A TL072")
w((5.5, 3.8), (5.2, 3.8), (5.2, 4.6), (7.3, 4.6), (7.3, 3.4)); w((7.0, 3.4), (7.4, 3.4)); nodo(7.3, 3.4)
# Sallen-Key
res_h(7.4, 8.8, 3.4, "R1 10 kΩ"); nodo(9.0, 3.4); w((8.8, 3.4), (9.0, 3.4))
res_h(9.0, 10.4, 3.4, "R2 10 kΩ"); w((10.4, 3.4), (11.2, 3.4)); nodo(10.8, 3.4)
cap_v(10.8, 0, 3.4, "C2\n1 µF")
w((9.0, 3.4), (9.0, 4.6)); cap_v(9.0, 4.6, 5.6, "C1 2,2 µF"); w((9.0, 5.6), (13.4, 5.6), (13.4, 3.8))
opamp(11.2, 3.8, "U1B TL072")
w((11.2, 4.2), (11.0, 4.2), (11.0, 5.0), (13.0, 5.0), (13.0, 3.8)); w((12.7, 3.8), (14.4, 3.8))
nodo(13.0, 3.8); nodo(13.4, 3.8)
ax.text(14.5, 3.8, "V_OUT → AI2+\n(DAQ, DIFF)", va="center", fontsize=8, color="C0")
# tierra
w((1, 0), (10.8, 0)); w((10.8, 0), (14.4, 0)); tierra(6.0, 0)
ax.text(14.5, 0, "→ AI2−", va="center", fontsize=8, color="C0")
ax.text(0.2, 6.3, "Canal PDT-103: lazo 4-20 mA → R shunt → seguidor → pasa-bajos Sallen-Key (fc = 10,7 Hz, Q = 0,74)",
        fontsize=9, weight="bold")
ax.text(0.2, -1.0, "U1 = TL072 alimentado a ±12 V. La fuente I_int representa la corriente de 60 Hz inducida en el lazo por los cables de potencia.",
        fontsize=7.5, color="0.3")
ax.set_xlim(-0.8, 16.5); ax.set_ylim(-1.3, 6.6)
dirfig = Path(__file__).resolve().parents[1] / "figuras"
dirfig.mkdir(exist_ok=True)
fig.tight_layout(); fig.savefig(dirfig / "esquematico_acondicionamiento.png", dpi=170)
plt.close(fig)

# ------------------------- Circuito 2: antialias VT-101 -------------------------
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.set_aspect("equal"); ax.axis("off")
fuente_v(3.0, 0, 3.4, "Salida del\nPCB 482C05\n(acelerómetro ICP)")
w((3.0, 3.4), (7.4, 3.4)); ax.text(4.0, 3.6, "V_IN", fontsize=8, color="C0")
res_h(7.4, 8.8, 3.4, "R1 10 kΩ"); nodo(9.0, 3.4); w((8.8, 3.4), (9.0, 3.4))
res_h(9.0, 10.4, 3.4, "R2 10 kΩ"); w((10.4, 3.4), (11.2, 3.4)); nodo(10.8, 3.4)
cap_v(10.8, 0, 3.4, "C2\n1,8 nF")
w((9.0, 3.4), (9.0, 4.6)); cap_v(9.0, 4.6, 5.6, "C1 3,9 nF"); w((9.0, 5.6), (13.4, 5.6), (13.4, 3.8))
opamp(11.2, 3.8, "U2A TL072")
w((11.2, 4.2), (11.0, 4.2), (11.0, 5.0), (13.0, 5.0), (13.0, 3.8)); w((12.7, 3.8), (14.4, 3.8))
nodo(13.0, 3.8); nodo(13.4, 3.8)
ax.text(14.5, 3.8, "V_OUT → AI0+\n(DAQ, DIFF)", va="center", fontsize=8, color="C0")
w((3.0, 0), (14.4, 0)); tierra(6.0, 0)
ax.text(14.5, 0, "→ AI0−", va="center", fontsize=8, color="C0")
ax.text(0.2, 6.3, "Canal VT-101: antialias Sallen-Key pasa-bajos de orden 2 (fc = 6,0 kHz, Q = 0,74), ganancia 1",
        fontsize=9, weight="bold")
ax.text(0.2, -1.0, "U2 = TL072 a ±12 V. Deja pasar la resonancia del rodamiento (3,2 kHz) y atenúa la resonancia de montaje del sensor (25 kHz).",
        fontsize=7.5, color="0.3")
ax.set_xlim(-0.8, 16.5); ax.set_ylim(-1.3, 6.6)
fig.tight_layout(); fig.savefig(dirfig / "esquematico_antialias_VT101.png", dpi=170)
print("Esquemas guardados en", dirfig)
