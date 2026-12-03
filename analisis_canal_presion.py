"""
analisis_canal_presion.py - Canal PDT-103 (presión diferencial del filtro).

Es el canal elegido para:
  1. simular el circuito de acondicionamiento (el mismo montado en Proteus):
     lazo 4-20 mA -> R shunt 250 Ω -> seguidor -> pasa-bajos Sallen-Key (fc ≈ 10,7 Hz);
  2. representar el muestreo y la cuantización de la DAQ;
  3. evaluar la mitigación de la interferencia de 60 Hz (DIFF vs NRSE, filtro, promedio).
Además compara DIFF vs NRSE en el canal de vibración, donde el efecto es más visible.

Uso: python analisis_canal_presion.py   (genera figuras en figuras/ y un resumen en datos/)
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

from src import config as C
from src import daq as D
from src import sensores as S
from src import procesamiento as P
from src import modelo_proceso as MP

RAIZ = Path(__file__).parent
FIG = RAIZ / "figuras"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 130})

R = C.DAQ["R_shunt_ohm"]
RANGO = C.SENSORES["PDT-103"]["rango_Pa"]
PA_POR_V = (RANGO[1] - RANGO[0]) / (16e-3 * R)       # 312,5 Pa por voltio
DP = 400.0                                            # punto de prueba [Pa]
I_DC = float(S.a_mA(DP, RANGO))                       # 9,12 mA
I_60, I_180 = C.INTERFERENCIA["corriente_inducida_mA"], 0.3 * C.INTERFERENCIA["corriente_inducida_mA"]
resumen = {}

# ---------------------------------------------------------------------------
# 1. Circuito de acondicionamiento: entrada vs salida (equivalente a Proteus)
# ---------------------------------------------------------------------------
fs_sim = 256_000
t = np.arange(0, 0.5, 1 / fs_sim)
i_lazo = I_DC + I_60 * np.sin(2 * np.pi * 60 * t) + I_180 * np.sin(2 * np.pi * 180 * t)   # mA
v_in = i_lazo * 1e-3 * R                                                                  # V en el shunt
_, v_out, _ = signal.lsim(D.TF_SK, v_in, t, X0=None)
# arranca desde el estado estacionario de DC para no mostrar el transitorio de encendido
_, v_out, _ = signal.lsim(D.TF_SK, v_in - v_in[0], t)
v_out += I_DC * 1e-3 * R

w, mag, fase = signal.bode(D.TF_SK, w=2 * np.pi * np.logspace(-1, 3, 400))
resumen["filtro"] = {"fc_Hz": round(D.FC_SK, 2), "Q": round(D.Q_SK, 3),
                     "gan_60Hz_dB": round(20 * np.log10(D.ATEN_60), 1),
                     "gan_180Hz_dB": round(20 * np.log10(D.ATEN_180), 1)}

fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
m = t > 0.3
ax[0].plot((t[m] - 0.3) * 1000, v_in[m], label="Entrada (V en R shunt)", color="0.55")
ax[0].plot((t[m] - 0.3) * 1000, v_out[m], label="Salida del filtro", color="C0", lw=1.6)
ax[0].set(xlabel="t [ms]", ylabel="Tensión [V]", title=f"Canal PDT-103: dP = {DP:.0f} Pa (I = {I_DC:.2f} mA)")
ax[0].legend(loc="upper right", fontsize=8)
ax[1].semilogx(w / 2 / np.pi, mag, color="C0")
ax[1].axvline(60, color="C3", ls="--", lw=1); ax[1].text(62, -5, "60 Hz", color="C3")
ax[1].axvline(D.FC_SK, color="0.4", ls=":", lw=1)
ax[1].set(xlabel="f [Hz]", ylabel="|H| [dB]", ylim=(-70, 5),
          title=f"Sallen-Key: fc = {D.FC_SK:.1f} Hz, Q = {D.Q_SK:.2f}")
fig.tight_layout(); fig.savefig(FIG / "acond_entrada_salida.png"); plt.close(fig)

rizado_in = (v_in[m].max() - v_in[m].min()) / 2
rizado_out = (v_out[m].max() - v_out[m].min()) / 2
resumen["filtro"]["rizado_entrada_mV"] = round(rizado_in * 1e3, 1)
resumen["filtro"]["rizado_salida_mV"] = round(rizado_out * 1e3, 2)

# ---------------------------------------------------------------------------
# 2. Muestreo y cuantización (16 bits, ±10 V) + caso didáctico de aliasing
# ---------------------------------------------------------------------------
fs = C.SIM["fs_Hz"]
rango_v = C.DAQ["canales"]["PDT-103"]["rango_V"]
q = D.lsb(rango_v)
idx = (np.arange(int(0.05 * fs)) * (fs_sim // fs)) + int(0.3 * fs_sim)
v_s = v_out[idx]
v_q16 = D.cuantizar(v_s, rango_v, 16)
v_q12 = D.cuantizar(v_s, rango_v, 12)
err16 = v_q16 - v_s

fig, ax = plt.subplots(1, 3, figsize=(10, 3.1))
tt = (t[idx] - 0.3) * 1000
ax[0].plot((t[m] - 0.3) * 1000, v_out[m], color="0.6", lw=1, label="Analógica")
ax[0].step(tt, v_q12, where="post", color="C3", lw=1, label="12 bits (comparación)")
ax[0].plot(tt, v_q16, ".", ms=2, color="C0", label="16 bits, 25,6 kS/s")
ax[0].set(xlim=(0, 20), xlabel="t [ms]", ylabel="V", title="Muestreo y cuantización")
ax[0].legend(fontsize=7)
ax[1].hist(err16 / q, bins=30, color="C0", alpha=0.8)
ax[1].set(xlabel="Error de cuantización [LSB]", ylabel="Cuentas",
          title=f"16 bits: LSB = {q*1e3:.3f} mV = {q*PA_POR_V:.3f} Pa")
# aliasing: muestrear la señal SIN filtro a 50 S/s convierte 60 Hz en 10 Hz
fs_baja = 50
tb = np.arange(0, 2, 1 / fs_baja)
sin_filtro = R * 1e-3 * (I_DC + I_60 * np.sin(2 * np.pi * 60 * tb + 0.5))
con_filtro = R * 1e-3 * (I_DC + D.ATEN_60 * I_60 * np.sin(2 * np.pi * 60 * tb + 0.5))
ax[2].plot(tb, (sin_filtro - I_DC * R * 1e-3) * PA_POR_V, "o-", ms=3, color="C3", label="Sin filtro: alias de 10 Hz")
ax[2].plot(tb, (con_filtro - I_DC * R * 1e-3) * PA_POR_V, "s-", ms=3, color="C0", label="Con Sallen-Key")
ax[2].set(xlabel="t [s]", ylabel="Error equivalente [Pa]", title="Aliasing si fs = 50 S/s")
ax[2].legend(fontsize=7)
fig.tight_layout(); fig.savefig(FIG / "muestreo_cuantizacion.png"); plt.close(fig)

resumen["cuantizacion"] = {"lsb_mV": round(q * 1e3, 4), "lsb_Pa": round(q * PA_POR_V, 4),
                           "error_rms_LSB": round(float(np.std(err16 / q)), 3),
                           "snr_teorico_dB": round(6.02 * 16 + 1.76, 1)}

# ---------------------------------------------------------------------------
# 3. Evaluación de la mitigación de interferencia (60 Hz) en el canal PDT-103
# ---------------------------------------------------------------------------
rng = np.random.default_rng(1)
tb = np.arange(int(fs * C.SIM["bloque_lento_s"])) / fs


def error_pa(modo, filtro, promedio, n=200):
    errs = []
    for _ in range(n):
        ph = rng.uniform(0, 2 * np.pi)
        g60, g180 = (D.ATEN_60, D.ATEN_180) if filtro else (1.0, 1.0)
        i = I_DC + I_60 * g60 * np.sin(2 * np.pi * 60 * tb + ph) + I_180 * g180 * np.sin(2 * np.pi * 180 * tb + ph)
        v = D.entrada_daq(i * 1e-3 * R, D.interferencia_modo_comun(tb, rng), modo)
        v = D.cuantizar(v, rango_v)
        if promedio:   # filtro digital pasa-bajos 2 Hz (fase cero) + promedio del bloque
            v = signal.sosfiltfilt(P.SOS_LENTO, v, padtype="even", padlen=len(v) - 1)
        lectura = v.mean() if promedio else v[rng.integers(len(v))]
        errs.append((lectura - I_DC * 1e-3 * R) * PA_POR_V)
    return float(np.max(np.abs(errs)))


casos = [("NRSE, sin filtro, 1 muestra", "NRSE", False, False),
         ("DIFF, sin filtro, 1 muestra", "DIFF", False, False),
         ("DIFF + Sallen-Key, 1 muestra", "DIFF", True, False),
         ("DIFF + Sallen-Key + filtro digital 2 Hz + promedio 0,5 s", "DIFF", True, True)]
resumen["mitigacion_PDT"] = [{"caso": c, "error_max_Pa": round(error_pa(*a), 3)} for c, *a in casos]

# ---------------------------------------------------------------------------
# 4. DIFF vs NRSE en el canal de vibración (falso pico de 60 Hz)
# ---------------------------------------------------------------------------
rng = np.random.default_rng(3)
est = MP.evolucion("normal", rng)
tv = np.arange(int(fs * C.SIM["ventana_s"])) / fs
acc = S.sensor_acelerometro(S.aceleracion_real(est, 0, tv, rng), fs, rng)
vcm = D.interferencia_modo_comun(tv, rng)
rv = C.DAQ["canales"]["VT-101"]["rango_V"]
ind = {}
for modo in ("NRSE", "DIFF"):
    ind[modo] = P.indicadores_vibracion(D.cuantizar(D.entrada_daq(acc, vcm, modo), rv), fs)
fig, ax = plt.subplots(figsize=(8, 3))
for modo, c in (("NRSE", "C3"), ("DIFF", "C0")):
    ax.plot(ind[modo]["f"], ind[modo]["amp"], color=c, lw=1,
            label=f"{modo}: v RMS = {ind[modo]['v_rms']:.2f} mm/s")
for f0, txt, fy in ((C.FR, "1X", 0.9), (2 * C.FR - 3, "2X", 0.9), (60 + 4, "60 Hz (red)", 0.78), (180, "180 Hz", 0.9), (C.BPF, "BPF", 0.9)):
    ax.annotate(txt, (f0, ax.get_ylim()[1] * fy), ha="center", fontsize=7, color="0.3")
ax.set(xlim=(0, 300), xlabel="f [Hz]", ylabel="Velocidad pico [mm/s]",
       title="Espectro de vibración (operación normal): efecto del modo de conexión")
ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(FIG / "diff_vs_nrse_vibracion.png"); plt.close(fig)
resumen["vibracion_modo"] = {m: round(ind[m]["v_rms"], 3) for m in ind}

(RAIZ / "datos").mkdir(exist_ok=True)
with open(RAIZ / "datos" / "resumen_canal_presion.json", "w", encoding="utf-8") as f:
    json.dump(resumen, f, ensure_ascii=False, indent=2)
print(json.dumps(resumen, ensure_ascii=False, indent=2))
