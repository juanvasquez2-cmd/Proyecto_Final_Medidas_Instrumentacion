"""
figuras.py - Figuras para la memoria técnica (P&ID, tendencias, espectros, dinámica).

Requiere haber ejecutado antes:  python generar_datos.py
Uso:  python figuras.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch
import numpy as np

from src import config as C

RAIZ = Path(__file__).parent
FIG = RAIZ / "figuras"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 9, "figure.dpi": 130})


# ---------------------------------------------------------------------------
# P&ID según ANSI/ISA-5.1
# ---------------------------------------------------------------------------
def burbuja(ax, x, y, letras, num, compartida=False, r=3.0):
    """Círculo de instrumento. compartida=True -> círculo dentro de cuadrado con línea
    horizontal (función en pantalla compartida, accesible al operador, ISA-5.1 Tabla 2)."""
    if compartida:
        ax.add_patch(Rectangle((x - r, y - r), 2 * r, 2 * r, fill=False, lw=1))
        ax.plot([x - r, x + r], [y, y], color="k", lw=0.8)
    ax.add_patch(Circle((x, y), r, fill=True, fc="white", ec="k", lw=1, zorder=3))
    if compartida:
        ax.plot([x - r, x + r], [y, y], color="k", lw=0.8, zorder=4)
    ax.text(x, y + r * 0.33, letras, ha="center", va="center", fontsize=6.5, weight="bold", zorder=5)
    ax.text(x, y - r * 0.4, num, ha="center", va="center", fontsize=6.5, zorder=5)


def senal(ax, pts):
    """Señal eléctrica analógica: línea discontinua (ISA-5.1 Tabla 10)."""
    xs, ys = zip(*pts)
    ax.plot(xs, ys, ls=(0, (4, 2)), color="k", lw=0.8)


def proceso(ax, pts, lw=2.2):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color="k", lw=lw, solid_capstyle="butt")


def pid():
    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.set_xlim(0, 110); ax.set_ylim(-6, 60); ax.set_aspect("equal"); ax.axis("off")

    # --- línea de proceso ---
    ax.annotate("", xy=(14, 30), xytext=(2, 30), arrowprops=dict(arrowstyle="-|>", lw=2.2, color="k"))
    ax.text(2, 32, "Aire con polvo\ndesde el proceso", fontsize=7)
    proceso(ax, [(14, 30), (22, 30)])
    ax.add_patch(Rectangle((22, 22), 10, 16, fill=False, lw=1.6))
    ax.plot([22, 32], [22, 38], color="k", lw=0.8, ls="--")
    ax.text(27, 19.5, "F-101\nFiltro de bolsas", ha="center", va="top", fontsize=7)
    proceso(ax, [(32, 30), (45, 30)])
    ax.add_patch(Circle((52, 30), 7, fill=False, lw=1.6))
    ax.text(52, 21.5, "K-101\nVentilador\ncentrífugo", ha="center", va="top", fontsize=7)
    proceso(ax, [(52, 37), (52, 55)])
    ax.annotate("", xy=(52, 58), xytext=(52, 55), arrowprops=dict(arrowstyle="-|>", lw=2.2))
    ax.text(53.5, 56, "Descarga", fontsize=7)
    # eje, rodamiento y motor
    proceso(ax, [(59, 30), (66, 30)], lw=1.2)
    ax.add_patch(Rectangle((60.8, 28.6), 2.4, 2.8, fc="0.8", ec="k", lw=0.8))
    ax.add_patch(Circle((70, 30), 4, fill=False, lw=1.6))
    ax.text(70, 30, "M", ha="center", va="center", fontsize=10, weight="bold")
    ax.text(70, 35.5, "M-101  7,5 kW\n440 V 1760 rpm", ha="center", fontsize=6.5)
    proceso(ax, [(70, 26), (70, 4)], lw=0.9)
    ax.text(70.8, 3.2, "Alimentación 440 V, 60 Hz\ndesde el CCM", fontsize=6.5, va="top")

    # --- instrumentos de campo ---
    burbuja(ax, 27, 46, "PDT", "103")
    ax.plot([19, 19, 25.2], [30, 46, 46], color="k", lw=0.6)     # tomas de presión (conexión a proceso)
    ax.plot([35, 35, 30], [30, 46, 46], color="k", lw=0.6)
    burbuja(ax, 64, 42, "VT", "101")
    ax.plot([63, 62], [39, 31.4], color="k", lw=0.6)
    burbuja(ax, 60, 18, "TT", "104")
    ax.plot([60.8, 62], [21, 28.6], color="k", lw=0.6)
    burbuja(ax, 76, 10, "IT", "102")
    ax.plot([73, 70], [10, 10], color="k", lw=0.6)
    ax.text(23.5, 49.5, "Dwyer 616KD", ha="right", fontsize=6)
    ax.text(68, 45.5, "PCB 603C01\n+ 482C05", fontsize=6)
    ax.text(55, 13.6, "WIKA TR10-C + T15", fontsize=6)
    ax.text(73, 5.2, "SCT-013-030", fontsize=6)

    # --- DAQ y HMI ---
    ax.add_patch(FancyBboxPatch((84, 18), 21, 14, boxstyle="round,pad=0.3", fc="0.93", ec="k"))
    ax.text(94.5, 26.5, "DAQ NI USB-6211", ha="center", fontsize=7.5, weight="bold")
    ax.text(94.5, 22.5, "AI0-AI3 diferencial\n16 bits, 25,6 kS/s/canal", ha="center", fontsize=6.3)
    senal(ax, [(67, 42), (81, 42), (81, 30.5), (84, 30.5)])
    senal(ax, [(27, 49), (27, 52.5), (82.5, 52.5), (82.5, 28.5), (84, 28.5)])
    senal(ax, [(63, 18), (83, 18), (83, 21), (84, 21)])
    senal(ax, [(79, 10), (87, 10), (87, 17.7)])
    # enlace de comunicación USB (línea con círculos)
    ax.plot([94.5, 94.5], [32.3, 38], color="k", lw=0.8)
    for yy in (33.8, 35.6):
        ax.add_patch(Circle((94.5, yy), 0.6, fill=False, lw=0.8))
    ax.text(95.5, 34.5, "USB", fontsize=6)
    ax.add_patch(Rectangle((84, 38), 22, 18, fill=False, ls="--", lw=0.8))
    ax.text(95, 54.2, "PC: HMI / SCADA", ha="center", fontsize=7.5, weight="bold")
    for x, (l, n) in zip((87, 92.5, 98, 103.5), (("VI", "101"), ("II", "102"), ("PDI", "103"), ("TI", "104"))):
        burbuja(ax, x, 47, l, n, compartida=True, r=2.4)
    ax.text(95, 41.5, "Alarmas: VAH/VAHH-101, PDAH/PDAHH-103,\nTAH/TAHH-104, IAH-102", ha="center", fontsize=6)

    # --- leyenda ---
    lx, ly = 2, 12
    ax.text(lx, ly + 2.5, "Convenciones (ANSI/ISA-5.1)", fontsize=7, weight="bold")
    proceso(ax, [(lx, ly), (lx + 6, ly)]); ax.text(lx + 7, ly, "Línea de proceso", fontsize=6.5, va="center")
    ax.plot([lx, lx + 6], [ly - 2.5] * 2, color="k", lw=0.6); ax.text(lx + 7, ly - 2.5, "Conexión al proceso", fontsize=6.5, va="center")
    senal(ax, [(lx, ly - 5), (lx + 6, ly - 5)]); ax.text(lx + 7, ly - 5, "Señal eléctrica (4-20 mA / V)", fontsize=6.5, va="center")
    ax.plot([lx, lx + 6], [ly - 7.5] * 2, color="k", lw=0.8)
    ax.add_patch(Circle((lx + 2, ly - 7.5), 0.5, fill=False, lw=0.8)); ax.add_patch(Circle((lx + 4, ly - 7.5), 0.5, fill=False, lw=0.8))
    ax.text(lx + 7, ly - 7.5, "Enlace de comunicación", fontsize=6.5, va="center")
    burbuja(ax, lx + 31, ly - 1, "XT", "", r=1.8); ax.text(lx + 34, ly - 1, "Instrumento de campo", fontsize=6.5, va="center")
    burbuja(ax, lx + 31, ly - 6, "XI", "", compartida=True, r=1.8); ax.text(lx + 34, ly - 6, "Función en HMI (pantalla compartida)", fontsize=6.5, va="center")
    ax.text(110, -5.5, "P&ID 001 - Sistema de extracción de aire | Medidas e Instrumentación - UTP", ha="right", fontsize=6.5, color="0.3")
    fig.tight_layout()
    fig.savefig(FIG / "pid.png", dpi=170)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Tendencias y espectros de los tres escenarios
# ---------------------------------------------------------------------------
def tendencias(datos):
    esc = datos["escenarios"]
    U = datos["meta"]["umbrales"]
    var = [("VT-101", "Vibración [mm/s RMS]", "VI-101"), ("IT-102", "Corriente [A RMS]", "II-102"),
           ("PDT-103", "dP filtro [Pa]", "PDI-103"), ("TT-104", "T rodamiento [°C]", "TI-104")]
    colores = {"normal": "C0", "filtro": "C1", "rodamiento": "C3"}
    fig, axs = plt.subplots(4, 1, figsize=(8.5, 8), sharex=True)
    for ax, (tag, lab, ut) in zip(axs, var):
        for n, e in esc.items():
            ax.plot(e["t_min"], e["medidas"][tag], color=colores[n], lw=1, label=e["nombre"])
        if ut != "II-102":
            ax.axhline(U[ut]["adv"], color="goldenrod", ls="--", lw=0.8)
            ax.axhline(U[ut]["alarma"], color="red", ls="--", lw=0.8)
        ax.set_ylabel(lab); ax.grid(alpha=0.3)
    axs[0].legend(fontsize=7, ncol=3, loc="upper left")
    axs[-1].set_xlabel("Tiempo de simulación [min] (tiempo comprimido)")
    fig.suptitle("Mediciones adquiridas en los tres escenarios (línea amarilla: advertencia, roja: alarma)", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "tendencias_escenarios.png"); plt.close(fig)


def espectros(datos):
    esc = datos["escenarios"]
    df = datos["meta"]["df_Hz"]
    fo = C.RODAMIENTO["BPFO"]
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.4))
    for n, c in (("rodamiento", "C3"), ("filtro", "C1"), ("normal", "C0")):
        s = esc[n]["espectros"][-1]
        f = np.arange(len(s["vib"])) * df
        axs[0].plot(f, s["vib"], color=c, lw=1, label=esc[n]["nombre"])
        f = np.arange(len(s["env"])) * df
        axs[1].plot(f, s["env"], color=c, lw=1, label=esc[n]["nombre"])
    axs[0].set(xlim=(0, 450), xlabel="f [Hz]", ylabel="Velocidad pico [mm/s]", title="Espectro de velocidad (10-1000 Hz)")
    axs[1].set(xlim=(0, 450), xlabel="f [Hz]", ylabel="Envolvente [m/s²]", title="Espectro de envolvente (banda 2-5 kHz)")
    for a in axs:
        top = a.get_ylim()[1]
        for f0, t in [(C.FR, "1X")] + [(h * fo, f"{h}×BPFO") for h in range(1, 5)]:
            a.axvline(f0, color="0.5", ls=":", lw=0.7)
            a.annotate(t, (f0, top * 0.93), ha="center", fontsize=6.5)
        a.grid(alpha=0.3); a.legend(fontsize=7, loc="center right")
    fig.tight_layout(); fig.savefig(FIG / "espectros_escenarios.png"); plt.close(fig)


def dinamica_sensores():
    t = np.linspace(0, 60, 600)
    fig, ax = plt.subplots(figsize=(6.5, 2.8))
    for tag, c, nota in (("TT-104", "C3", "TR10-C, t90 = 25 s de la hoja"), ("PDT-103", "C0", "adoptada para el modelo")):
        tau = C.SENSORES[tag]["tau_s"]
        ax.plot(t, 1 - np.exp(-t / tau), color=c, label=f"{tag}: τ = {tau:.1f} s ({nota})")
    ax.set(xlabel="t [s]", ylabel="Respuesta normalizada", title="Respuesta al escalón de los sensores lentos (1er orden)")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / "dinamica_sensores.png"); plt.close(fig)


if __name__ == "__main__":
    with open(RAIZ / "datos" / "resultados.json", encoding="utf-8") as f:
        datos = json.load(f)
    pid(); tendencias(datos); espectros(datos); dinamica_sensores()
    print("Figuras guardadas en", FIG)
