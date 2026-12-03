"""
sensores.py - Señales físicas rápidas y modelos de los sensores.

Cada función representa una etapa de la cadena de medida:
    variable física  ->  sensor (estático + dinámico)  ->  señal eléctrica
La interferencia de 60 Hz se agrega en daq.py porque depende del modo de
conexión (DIFF / NRSE) elegido en la tarjeta.
"""
import numpy as np
from scipy import signal
from . import config as C

G = 9.81


# ---------------------------------------------------------------------------
# Vibración: PCB 603C01 (acelerómetro ICP) + PCB 482C05 (ganancia x1)
# ---------------------------------------------------------------------------
def aceleracion_real(est, k, t, rng):
    """Aceleración radial [g] en el rodamiento a partir de las componentes de velocidad."""
    comps = [  # (frecuencia Hz, velocidad pico mm/s, fase)
        (C.FR, est["v1x"][k], 0.3),
        (2 * C.FR, est["v2x"][k], 1.1),
        (3 * C.FR, 0.20, 2.0),
        (C.BPF, est["vbpf"][k], 0.7),
    ]
    fo = C.RODAMIENTO["BPFO"]
    comps += [(h * fo, est["vbpfo"][k][h - 1], 0.4 * h) for h in range(1, 5)]
    a = np.zeros_like(t)
    for f, vpk, ph in comps:
        a_pk = 2 * np.pi * f * vpk / 1000.0          # m/s^2
        a += a_pk / G * np.sin(2 * np.pi * f * t + ph + rng.uniform(-0.05, 0.05))
    a += impactos_rodamiento(t, est["impacto_g"][k], rng)
    # ruido mecánico de banda ancha (flujo turbulento, rodamientos sanos)
    a += rng.normal(0, 0.015, t.size)
    return a


def impactos_rodamiento(t, amp_g, rng):
    """Tren de impactos a BPFO que excitan la resonancia estructural (seno amortiguado).
    Se agrega un 1 % de variación aleatoria del periodo (deslizamiento de las bolas)."""
    r = C.RODAMIENTO
    fs = 1 / (t[1] - t[0])
    wn = 2 * np.pi * r["f_resonancia_Hz"]
    tau = 1 / (r["amortiguamiento"] * wn)
    n_imp = int(6 * tau * fs)
    h = np.exp(-np.arange(n_imp) / fs / tau) * np.sin(wn * np.arange(n_imp) / fs)
    tren = np.zeros(t.size)
    tk = rng.uniform(0, 1 / r["BPFO"])
    while tk < t[-1]:
        i = int(tk * fs)
        tren[i] += amp_g * (1 + 0.1 * rng.normal())
        tk += (1 / r["BPFO"]) * (1 + 0.01 * rng.normal())
    return np.convolve(tren, h)[: t.size]


def sensor_acelerometro(a_g, fs, rng):
    """Salida [V]: sensibilidad de calibración, paso-alto 0,5 Hz (acople AC) y ruido propio."""
    s = C.SENSORES["VT-101"]
    v = s["sensibilidad_real_V_g"] * a_g
    b, a = signal.butter(1, s["f_min_Hz"] / (fs / 2), "highpass")
    v = signal.lfilter(b, a, v)
    v += rng.normal(0, s["ruido_g_rms"] * s["sensibilidad_real_V_g"], v.size)
    return np.clip(v, -5.0, 5.0)  # saturación a ±50 g


# ---------------------------------------------------------------------------
# Corriente: YHDC SCT-013-030 (transformador de corriente con salida 1 V)
# ---------------------------------------------------------------------------
def corriente_real(est, k, t, rng):
    """Corriente de fase [A] con armónicos de la red y modulación residual."""
    f1 = C.MOTOR["frecuencia_Hz"]
    Irms = est["I"][k]
    m = est["m_mod"][k]
    ph = rng.uniform(0, 2 * np.pi)
    i = np.sqrt(2) * Irms * (1 + m * np.cos(2 * np.pi * C.FR * t)) * np.sin(2 * np.pi * f1 * t + ph)
    i += np.sqrt(2) * Irms * 0.030 * np.sin(2 * np.pi * 5 * f1 * t + 0.4)   # 5° armónico
    i += np.sqrt(2) * Irms * 0.015 * np.sin(2 * np.pi * 7 * f1 * t + 1.3)   # 7° armónico
    i += rng.normal(0, 0.03, t.size)
    return i


def sensor_tc(i_A, rng):
    s = C.SENSORES["IT-102"]
    return i_A * s["relacion_V_A"] * (1 + s["error_ganancia"]) + rng.normal(0, 50e-6, i_A.size)


# ---------------------------------------------------------------------------
# Transmisores 4-20 mA: Dwyer 616KD (dP) y WIKA TR10-C + T15 (temperatura)
# ---------------------------------------------------------------------------
def a_mA(valor, rango):
    lo, hi = rango
    return 4.0 + 16.0 * (np.asarray(valor) - lo) / (hi - lo)


def de_mA(mA, rango):
    lo, hi = rango
    return lo + (np.asarray(mA) - 4.0) * (hi - lo) / 16.0


def primer_orden(x, tau, dt):
    """Respuesta dinámica de primer orden muestreada cada dt (modelo del sensor)."""
    y = np.empty_like(x, dtype=float)
    y[0] = x[0]
    a = 1 - np.exp(-dt / tau)
    for k in range(1, len(x)):
        y[k] = y[k - 1] + a * (x[k] - y[k - 1])
    return y


def transmisor_dp(dp_real, dt, rng):
    s = C.SENSORES["PDT-103"]
    span = s["rango_Pa"][1] - s["rango_Pa"][0]
    medido = dp_real + 0.001 * span                       # error de cero (+0,1 % FS, dentro de ±0,25 %)
    medido = primer_orden(medido, s["tau_s"], dt)
    medido = medido + rng.normal(0, 0.3, len(medido))     # ruido propio
    return np.clip(a_mA(medido, s["rango_Pa"]), 3.8, 20.5)  # límites NAMUR NE43


def transmisor_temp(T_real, dt, rng):
    s = C.SENSORES["TT-104"]
    # Pt100 clase A: tolerancia ±(0,15 + 0,002|t|) °C; se usa la mitad como error fijo
    medido = T_real + 0.5 * (0.15 + 0.002 * np.abs(T_real))
    medido = primer_orden(medido, s["tau_s"], dt)
    medido = medido + rng.normal(0, 0.05, len(medido))
    return np.clip(a_mA(medido, s["rango_C"]), 3.8, 20.5)
