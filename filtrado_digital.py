"""
filtrado_digital.py - Filtrado digital, ventanas, STFT, métricas y filtro antialias.

  1. Filtros digitales (scipy.signal, Butterworth + sosfiltfilt) para los cuatro canales:
     señal y FFT antes y después, respuesta real frente al diseño.
  2. Comparación de ventanas (rectangular, Hann, flat-top) en la amplitud de BPFO.
  3. Espectrograma (STFT) de la vibración mientras avanza la falla del rodamiento.
  4. Métricas: RMS, frecuencia dominante, SNR, THD, curtosis y factor de cresta.
  5. Circuito 2: antialias Sallen-Key del canal VT-101 (fc = 6,0 kHz).

Uso: python filtrado_digital.py   (figuras en figuras/, métricas en datos/metricas_filtrado.json)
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
from src import modelo_proceso as MP
from src import procesamiento as P
from src import sensores as S

RAIZ = Path(__file__).parent
FIG = RAIZ / "figuras"
FIG.mkdir(exist_ok=True)
(RAIZ / "datos").mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 8.5, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 130})
FS = C.SIM["fs_Hz"]
G = 9.81
FO = C.RODAMIENTO["BPFO"]
res = {}

# --------------------------------------------------------------------------
# Señales adquiridas al final del escenario de falla de rodamiento
# --------------------------------------------------------------------------
rng = np.random.default_rng(11)
est = MP.evolucion("rodamiento", rng)
k = len(est["t_min"]) - 1
t = np.arange(int(FS * C.SIM["ventana_s"])) / FS
vcm = D.interferencia_modo_comun(t, rng)
v_acc = D.cuantizar(D.entrada_daq(S.sensor_acelerometro(S.aceleracion_real(est, k, t, rng), FS, rng), vcm, "DIFF"), 5)
v_ct = D.cuantizar(D.entrada_daq(S.sensor_tc(S.corriente_real(est, k, t, rng), rng), vcm, "DIFF"), 1)
a_cruda = v_acc / C.SENSORES["VT-101"]["sensibilidad_V_g"] * G
a_filt = signal.sosfiltfilt(P.SOS_VIB, a_cruda - a_cruda.mean(), padtype="even", padlen=2000)
i_cruda = v_ct / C.SENSORES["IT-102"]["relacion_V_A"]
i_filt = signal.sosfiltfilt(P.SOS_COR, i_cruda, padtype="even", padlen=2000)

fA, A0 = P.espectro_amplitud(a_cruda, FS)
_, A1 = P.espectro_amplitud(a_filt, FS)
fI, I0 = P.espectro_amplitud(i_cruda, FS)
_, I1 = P.espectro_amplitud(i_filt, FS)
picos_v = [C.FR * h for h in (1, 2, 3)] + [C.BPF] + [FO * h for h in range(1, 5)]
picos_i = [60 * h for h in range(1, 14)]

# canal lento PDT-103: bloque de 0,5 s a la salida del Sallen-Key (rizado residual) y filtro digital
tb = np.arange(int(FS * C.SIM["bloque_lento_s"])) / FS
R = C.DAQ["R_shunt_ohm"]
i_lazo = 9.12 + 0.4 * (D.ATEN_60 * np.sin(2 * np.pi * 60 * tb + 0.3) + 0.3 * D.ATEN_180 * np.sin(2 * np.pi * 180 * tb))
v_dp = D.cuantizar(D.entrada_daq(i_lazo * 1e-3 * R + rng.normal(0, 100e-6, tb.size),
                                 D.interferencia_modo_comun(tb, rng), "DIFF"), 10)
v_dp_f = signal.sosfiltfilt(P.SOS_LENTO, v_dp, padtype="even", padlen=len(v_dp) - 1)
pa = lambda v: (v / R * 1e3 - 4) * 1250 / 16

ind_v = P.indicadores_vibracion(v_acc, FS)
ind_i = P.indicadores_corriente(v_ct, FS, ind_v["fr"])
res["metricas"] = {
    "vibracion": {"v_rms_mm_s": round(ind_v["v_rms"], 2),
                  "f_dominante_velocidad_Hz": round(float(ind_v["f"][np.argmax(ind_v["amp"][ind_v["f"] < 1000])]), 2),
                  "snr_antes_dB": round(P.snr_picos(fA, A0, picos_v, (0.5, FS / 2)), 1),
                  "snr_despues_dB": round(P.snr_picos(fA, A1, picos_v, (0.5, FS / 2)), 1),
                  "curtosis": round(ind_v["curtosis"], 2), "factor_cresta": round(ind_v["cresta"], 2),
                  "bpfo_envolvente_dB": round(ind_v["bpfo_env_db"], 1), "zona_ISO20816_3": ind_v["zona"]},
    "corriente": {"i_rms_A": round(ind_i["i_rms"], 3), "f_dominante_Hz": ind_i["f1"],
                  "thd_%": round(ind_i["thd"], 2),
                  "snr_antes_dB": round(P.snr_picos(fI, I0, picos_i, (0.5, FS / 2)), 1),
                  "snr_despues_dB": round(P.snr_picos(fI, I1, picos_i, (0.5, FS / 2)), 1)},
    "presion": {"rizado_antes_Pa": round(float(np.ptp(pa(v_dp)) / 2), 2),
                "rizado_despues_Pa": round(float(np.ptp(pa(v_dp_f[len(v_dp) // 4: -len(v_dp) // 4])) / 2), 3)},
}


# ----------------------- respuesta real vs. diseño -----------------------
def corte_3db(sos, fs, zona):
    """Frecuencias -3 dB medidas de la respuesta EFECTIVA de filtfilt (|H|^2)."""
    f, h = signal.sosfreqz(sos, worN=2 ** 20, fs=fs)
    g = 2 * 20 * np.log10(np.maximum(np.abs(h), 1e-12))
    m = (f > zona[0]) & (f < zona[1])
    idx = np.where(np.diff(np.sign(g[m] + 3)))[0]
    return [round(float(f[m][i]), 2) for i in idx], f, g


cv, f_v, g_v = corte_3db(P.SOS_VIB, FS, (1, FS / 2 - 1))
ci, f_i, g_i = corte_3db(P.SOS_COR, FS, (1, FS / 2 - 1))
cl, f_l, g_l = corte_3db(P.SOS_LENTO, FS, (0.01, 100))
ce, f_e, g_e = corte_3db(P.SOS_ENV, FS, (100, FS / 2 - 1))
gan = lambda f, g, x: round(float(np.interp(x, f, g)), 1)
res["filtros_digitales"] = [
    {"canal": "VT-101 (severidad)", "tipo": "Butterworth pasa-banda, orden 4", "diseno_Hz": "10 y 1000",
     "medido_-3dB_Hz": cv, "ganancia_BPFO_dB": gan(f_v, g_v, FO)},
    {"canal": "VT-101 (envolvente)", "tipo": "Butterworth pasa-banda, orden 4", "diseno_Hz": "2000 y 5000",
     "medido_-3dB_Hz": ce, "ganancia_3200Hz_dB": gan(f_e, g_e, 3200)},
    {"canal": "IT-102", "tipo": "Butterworth pasa-bajos, orden 4", "diseno_Hz": "1000",
     "medido_-3dB_Hz": ci, "ganancia_780Hz_dB": gan(f_i, g_i, 780)},
    {"canal": "PDT-103 / TT-104", "tipo": "Butterworth pasa-bajos, orden 2", "diseno_Hz": "2",
     "medido_-3dB_Hz": cl, "ganancia_60Hz_dB": gan(f_l, g_l, 60)},
]

# ------------------------------ Figura: filtrado ---------------------------
fig, ax = plt.subplots(2, 2, figsize=(10, 6))
n0, n1 = int(0.2 * FS), int(0.26 * FS)
ax[0, 0].plot(t[n0:n1] * 1000, a_cruda[n0:n1], color="0.6", lw=0.7, label="Antes (cruda)")
ax[0, 0].plot(t[n0:n1] * 1000, a_filt[n0:n1], color="C0", lw=1.3, label="Después (10-1000 Hz)")
ax[0, 0].set(xlabel="t [ms]", ylabel="Aceleración [m/s²]", title="VT-101: impactos del rodamiento y señal filtrada")
ax[0, 0].legend(fontsize=7)
ax[0, 1].semilogy(fA, A0, color="0.6", lw=0.6, label="Antes")
ax[0, 1].semilogy(fA, A1, color="C0", lw=0.8, label="Después (10-1000 Hz)")
ax[0, 1].axvspan(2000, 5000, color="C1", alpha=0.12, label="Banda de envolvente")
ax[0, 1].set(xlim=(0, FS / 2), ylim=(1e-5, 10), xlabel="f [Hz]", ylabel="Aceleración pico [m/s²]",
             title=f"FFT VT-101: SNR {res['metricas']['vibracion']['snr_antes_dB']} → {res['metricas']['vibracion']['snr_despues_dB']} dB")
ax[0, 1].legend(fontsize=7, loc="upper right")
ax[1, 0].plot(tb * 1000, pa(v_dp), color="0.6", lw=0.7, label="Antes (salida del Sallen-Key)")
ax[1, 0].plot(tb * 1000, pa(v_dp_f), color="C0", lw=1.6, label="Después (pasa-bajos 2 Hz)")
ax[1, 0].set(xlabel="t [ms]", ylabel="dP [Pa]", title="PDT-103: bloque de 0,5 s antes y después del filtro digital")
ax[1, 0].legend(fontsize=7, loc="upper right")
for f, g, lab in ((f_v, g_v, "VT-101 pasa-banda 10-1000 Hz"), (f_e, g_e, "VT-101 envolvente 2-5 kHz"),
                  (f_i, g_i, "IT-102 pasa-bajos 1 kHz"), (f_l, g_l, "PDT/TT pasa-bajos 2 Hz")):
    ax[1, 1].semilogx(f[1:], g[1:], lw=1.2, label=lab)
ax[1, 1].axhline(-3, color="0.4", ls=":", lw=0.8)
ax[1, 1].set(xlim=(0.1, FS / 2), ylim=(-80, 5), xlabel="f [Hz]", ylabel="|H|² [dB] (filtfilt)",
             title="Respuesta de los filtros digitales")
ax[1, 1].legend(fontsize=6.5)
fig.tight_layout(); fig.savefig(FIG / "filtrado_digital.png"); plt.close(fig)

# --------------------------- ventanas (BPFO) -------------------------------
# Prueba controlada: tono de 8 mm/s en BPFO + 1X + ruido, ventana de 1 s (Δf = 1 Hz).
# BPFO = 104,57 Hz cae a 0,57 líneas de la FFT, el caso en que más importa la ventana.
tw = np.arange(FS) / FS
real = 8.0
vel = (real * np.sin(2 * np.pi * FO * tw) + 2.0 * np.sin(2 * np.pi * C.FR * tw)
       + np.random.default_rng(2).normal(0, 0.05, tw.size))
n = len(vel)
ventanas = {"Rectangular": np.ones(n), "Hann": signal.windows.hann(n), "Flat-top": signal.windows.flattop(n)}
res["ventanas"] = []
fig, ax = plt.subplots(1, 2, figsize=(10, 3.3))
for (nom, w), c in zip(ventanas.items(), ("C3", "C0", "C2")):
    amp = 2 * np.abs(np.fft.rfft(vel * w)) / w.sum()
    f = np.fft.rfftfreq(n, 1 / FS)
    _, a1 = P.pico_cerca(f, amp, FO, 1.5)
    fuga = 20 * np.log10(P.pico_cerca(f, amp, FO + 8, 1.0)[1] / a1)
    res["ventanas"].append({"ventana": nom, "bpfo_mm_s": round(float(a1), 3),
                            "error_%": round(100 * (a1 / real - 1), 1), "fuga_a_8Hz_dB": round(float(fuga), 1)})
    ax[0].plot(f, 20 * np.log10(np.maximum(amp, 1e-6)), color=c, lw=1, marker=".", ms=3, label=nom)
ax[0].set(xlim=(90, 120), ylim=(-70, 25), xlabel="f [Hz]", ylabel="Velocidad [dB re 1 mm/s]",
          title=f"Ventanas en BPFO ({FO:.2f} Hz) con Δf = 1 Hz")
ax[0].legend(fontsize=7)

# --------------------------- STFT ------------------------------------------
# 60 s de vibración con la falla creciendo de 0 a 1 (rampa comprimida)
T = 60
fs_st = 6400                                       # basta para ver 0-1 kHz
tt = np.arange(T * fs_st) / fs_st
u = tt / T
acc = (2 * np.pi * C.FR * 2.0 / 1000 * np.sin(2 * np.pi * C.FR * tt)
       + 2 * np.pi * C.BPF * 0.8 / 1000 * np.sin(2 * np.pi * C.BPF * tt + 0.7)
       + np.random.default_rng(5).normal(0, 0.015 * G, tt.size))
for h, vpk in enumerate([8.0, 5.0, 3.5, 2.5], start=1):
    acc += 2 * np.pi * h * FO * vpk * u ** 1.3 / 1000 * np.sin(2 * np.pi * h * FO * tt + h)
f_s, t_s, Sxx = signal.spectrogram(acc, fs_st, window="hann", nperseg=4096, noverlap=2048)
v_st = np.sqrt(Sxx) / (2 * np.pi * np.maximum(f_s[:, None], 1))
m = (f_s >= 5) & (f_s <= 500)
z = 20 * np.log10(v_st[m] + 1e-12)
pc = ax[1].pcolormesh(t_s, f_s[m], z, shading="auto", cmap="viridis", vmin=z.max() - 40, vmax=z.max())
for h in range(1, 5):
    ax[1].annotate(f"{h}×BPFO", (2, h * FO + 6), color="w", fontsize=7)
ax[1].annotate("1X", (2, C.FR + 6), color="w", fontsize=7)
ax[1].set(xlabel="t [s] (falla creciente)", ylabel="f [Hz]", title="Espectrograma STFT de VT-101 (Hann, 0,64 s)")
fig.colorbar(pc, ax=ax[1], label="dB (velocidad)")
fig.tight_layout(); fig.savefig(FIG / "ventanas_stft.png"); plt.close(fig)

# ----------------- Circuito 2: antialias Sallen-Key VT-101 ----------------
Rk, C1, C2 = 10e3, 3.9e-9, 1.8e-9
w0 = 1 / (Rk * np.sqrt(C1 * C2)); Q = np.sqrt(C1 * C2) / (2 * C2)
tf = signal.TransferFunction([w0 ** 2], [1, w0 / Q, w0 ** 2])
fc = w0 / (2 * np.pi)
f_hf = C.SENSORES["VT-101"]["f_resonancia_Hz"]      # resonancia de montaje del acelerómetro, 25 kHz
fs_sim = 512_000
ts = np.arange(0, 0.1, 1 / fs_sim)
vin = (0.102 * 2.0 * np.sin(2 * np.pi * 3200 * ts)                 # 2 g de la resonancia del rodamiento
       + 0.05 * np.sin(2 * np.pi * f_hf * ts))                     # resonancia de montaje (ruido)
_, vout, _ = signal.lsim(tf, vin, ts)
resp = lambda f: float(20 * np.log10(abs(signal.freqresp(tf, [2 * np.pi * f])[1][0])))
alias = abs(f_hf - FS)
res["antialias_VT101"] = {"R1=R2_ohm": Rk, "C1_F": C1, "C2_F": C2, "fc_Hz": round(fc, 0), "Q": round(Q, 3),
                          "gan_3k2Hz_dB": round(resp(3200), 2), "gan_nyquist_dB": round(resp(FS / 2), 1),
                          "gan_25kHz_dB": round(resp(f_hf), 1), "alias_de_25kHz_en_Hz": alias}
idx = np.arange(0, len(ts), fs_sim // FS)
fig, ax = plt.subplots(1, 2, figsize=(10, 3.1))
m = (ts > 0.05) & (ts < 0.052)
ax[0].plot((ts[m] - 0.05) * 1000, vin[m], color="0.6", lw=0.8, label="Entrada (salida del 482C05)")
ax[0].plot((ts[m] - 0.05) * 1000, vout[m], color="C0", lw=1.4, label="Salida antialias")
ax[0].set(xlabel="t [ms]", ylabel="V", title=f"Antialias VT-101: Sallen-Key fc = {fc:.0f} Hz, Q = {Q:.2f}")
ax[0].legend(fontsize=7)
for sig, c, lab in ((vin, "C3", "Sin antialias"), (vout, "C0", "Con antialias")):
    s = sig[idx][len(idx) // 2:]
    f, amp = P.espectro_amplitud(s, FS)
    ax[1].semilogy(f, amp, color=c, lw=0.9, label=lab)
ax[1].axvline(alias, color="0.4", ls=":"); ax[1].text(alias + 80, 0.02, f"alias de 25 kHz → {alias:.0f} Hz", fontsize=7)
ax[1].set(xlim=(0, 4000), ylim=(1e-6, 1), xlabel="f [Hz]", ylabel="V pico", title="Espectro muestreado a 25,6 kS/s")
ax[1].legend(fontsize=7)
fig.tight_layout(); fig.savefig(FIG / "antialias_vibracion.png"); plt.close(fig)

with open(RAIZ / "datos" / "metricas_filtrado.json", "w", encoding="utf-8") as fh:
    json.dump(res, fh, ensure_ascii=False, indent=2)
print(json.dumps(res, ensure_ascii=False, indent=2))
