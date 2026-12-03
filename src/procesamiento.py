"""
procesamiento.py - Cálculo de indicadores a partir de las señales ADQUIRIDAS.

Dominio espectral : vibración y corriente (FFT con ventana de Hann).
Dominio temporal  : presión diferencial y temperatura (valor, pendiente).
Rodamiento        : análisis de envolvente (pasa-banda alrededor de la resonancia,
                    transformada de Hilbert, FFT de la envolvente), curtosis y factor de cresta.
Ningún indicador usa la etiqueta del escenario: sólo las muestras medidas.
"""
import numpy as np
from scipy import signal
from . import config as C

G = 9.81
FS = C.SIM["fs_Hz"]

# ---------------- filtros digitales (se aplican con filtfilt: fase cero) ----------------
# Vibración: pasa-banda Butterworth orden 4, 10-1000 Hz = banda de severidad ISO 20816-3.
#   Quita la deriva/DC del acople AC y el ruido de alta frecuencia (> 1 kHz).
SOS_VIB = signal.butter(4, [10, 1000], btype="bandpass", fs=FS, output="sos")
# Corriente: pasa-bajos Butterworth orden 4, 1 kHz. Conserva hasta el 13.er armónico (780 Hz).
SOS_COR = signal.butter(4, 1000, btype="lowpass", fs=FS, output="sos")
# Presión y temperatura: pasa-bajos Butterworth orden 2, 2 Hz (las variables cambian en minutos).
SOS_LENTO = signal.butter(2, 2, btype="lowpass", fs=FS, output="sos")
# Envolvente del rodamiento: pasa-banda Butterworth orden 4, 2-5 kHz (rodea la resonancia de 3,2 kHz).
SOS_ENV = signal.butter(4, [2000, 5000], btype="bandpass", fs=FS, output="sos")


def zona_iso20816(v_rms):
    """Zona de severidad ISO 20816-3:2026, Grupo 3, soporte rígido (límites en config.ZONAS_ISO20816)."""
    ab, bc, cd = C.ZONAS_ISO20816
    return "A" if v_rms < ab else "B" if v_rms < bc else "C" if v_rms < cd else "D"


def envolvente(a, fs):
    """Espectro de envolvente: pasa-banda 2-5 kHz -> |Hilbert| -> FFT. Devuelve f, amplitud [m/s2]."""
    x = signal.sosfiltfilt(SOS_ENV, a - a.mean(), padtype="even", padlen=2000)
    env = np.abs(signal.hilbert(x))
    f, amp = espectro_amplitud(env, fs)
    return f, amp, x


def indicadores_rodamiento(a, fs):
    """Firma de rodamiento a partir de la aceleración [m/s2]."""
    f, amp, x = envolvente(a, fs)
    fo = C.RODAMIENTO["BPFO"]
    piso = np.median(amp[(f > 20) & (f < 500)])
    _, a1 = pico_cerca(f, amp, fo, 1.0)
    _, a2 = pico_cerca(f, amp, 2 * fo, 1.0)
    curt = float(np.mean((x - x.mean()) ** 4) / np.var(x) ** 2)            # curtosis de la banda 2-5 kHz
    cresta = float(np.max(np.abs(a - a.mean())) / np.std(a))                # factor de cresta global
    return {"bpfo_env": float(a1), "bpfo2_env": float(a2),
            "bpfo_env_db": float(20 * np.log10(a1 / max(piso, 1e-12))),
            "curtosis": curt, "cresta": cresta, "f_env": f, "amp_env": amp}


def snr_picos(f, amp, picos, banda, ancho=1.0):
    """SNR [dB]: potencia en los picos de interés frente al resto de la banda (espectro con Hann)."""
    m_b = (f >= banda[0]) & (f <= banda[1])
    m_s = np.zeros_like(m_b)
    for p in picos:
        m_s |= (f > p - ancho) & (f < p + ancho)
    ps = np.sum(amp[m_b & m_s] ** 2)
    pn = np.sum(amp[m_b & ~m_s] ** 2)
    return float(10 * np.log10(ps / max(pn, 1e-30)))


def espectro_amplitud(x, fs):
    """Espectro de amplitud de un lado (pico) con ventana de Hann corregida."""
    n = len(x)
    w = np.hanning(n)
    X = np.fft.rfft((x - x.mean()) * w)
    amp = 2 * np.abs(X) / w.sum()
    f = np.fft.rfftfreq(n, 1 / fs)
    return f, amp


def pico_cerca(f, amp, f0, ancho=1.0):
    m = (f > f0 - ancho) & (f < f0 + ancho)
    i = np.argmax(amp[m])
    return f[m][i], amp[m][i]


def indicadores_vibracion(v_volt, fs):
    """
    v_volt: tensión adquirida del acelerómetro.
    1) aceleración [m/s^2] = V / sensibilidad nominal
    2) integración en frecuencia a velocidad, banda 10-1000 Hz (ISO 20816-3 / ISO 14694)
    3) velocidad RMS global, amplitud 1X, fracción de energía en 1X.
    """
    sens = C.SENSORES["VT-101"]["sensibilidad_V_g"]
    a_cruda = v_volt / sens * G
    # filtrado digital 10-1000 Hz; extensión par de 0,2 s para evitar transitorios en los bordes
    a = signal.sosfiltfilt(SOS_VIB, a_cruda - a_cruda.mean(), padtype="even", padlen=2000)
    n = len(a)
    A = np.fft.rfft(a)
    f = np.fft.rfftfreq(n, 1 / fs)
    banda = (f >= 10) & (f <= 1000)                        # banda de severidad
    V = np.zeros_like(A)
    V[banda] = A[banda] / (1j * 2 * np.pi * f[banda])
    vel = np.fft.irfft(V, n) * 1000.0                      # mm/s
    v_rms = float(np.sqrt(np.mean(vel ** 2)))

    fv, amp_v = espectro_amplitud(vel, fs)                  # mm/s pico
    # velocidad de giro estimada desde el espectro (pico mayor entre 25 y 32 Hz)
    m = (fv > 25) & (fv < 32)
    fr_est = float(fv[m][np.argmax(amp_v[m])])
    _, a1x = pico_cerca(fv, amp_v, fr_est, 0.6)
    _, a2x = pico_cerca(fv, amp_v, 2 * fr_est, 0.6)
    frac_1x = float((a1x / np.sqrt(2)) ** 2 / max(v_rms ** 2, 1e-12))
    fo = C.RODAMIENTO["BPFO"]
    _, abpfo = pico_cerca(fv, amp_v, fo, 1.0)
    snr = snr_picos(fv, amp_v, [fr_est, 2 * fr_est, 3 * fr_est, C.VENTILADOR["alabes"] * fr_est]
                    + [h * fo for h in range(1, 5)], (10, 1000))
    rod = indicadores_rodamiento(a_cruda, fs)
    return {"v_rms": v_rms, "a1x": float(a1x), "a2x": float(a2x), "fr": fr_est,
            "frac_1x": min(frac_1x, 1.0), "snr": snr, "zona": zona_iso20816(v_rms),
            "a_bpfo": float(abpfo), **rod,
            "f": fv, "amp": amp_v, "a_cruda": a_cruda, "a_filt": a}


def indicadores_corriente(v_volt, fs, fr):
    """Corriente RMS, distorsión y bandas laterales f1 ± fr (análisis MCSA)."""
    i_cruda = v_volt / C.SENSORES["IT-102"]["relacion_V_A"]
    i = signal.sosfiltfilt(SOS_COR, i_cruda, padtype="even", padlen=2000)                # filtrado digital < 1 kHz
    i_rms = float(np.sqrt(np.mean(i ** 2)))
    f, amp = espectro_amplitud(i, fs)
    f1, a1 = pico_cerca(f, amp, C.MOTOR["frecuencia_Hz"], 1.0)
    _, a_inf = pico_cerca(f, amp, f1 - fr, 0.6)
    _, a_sup = pico_cerca(f, amp, f1 + fr, 0.6)
    sb_db = float(20 * np.log10(max(a_inf, a_sup) / a1))
    armon = [pico_cerca(f, amp, h * f1, 1.0)[1] for h in range(2, 14)]
    thd = float(np.sqrt(np.sum(np.square(armon))) / a1 * 100)
    db = 20 * np.log10(np.maximum(amp, 1e-9) / a1)
    snr = snr_picos(f, amp, [h * f1 for h in range(1, 14)] + [f1 - fr, f1 + fr], (5, 1000))
    return {"i_rms": i_rms, "f1": float(f1), "sb_db": sb_db, "thd": thd, "snr": snr, "f": f, "db": db}


def pendiente(y, dt_min, n=30):
    """Pendiente por mínimos cuadrados de las últimas n muestras [unidad/min]."""
    y = np.asarray(y)
    p = np.full(len(y), np.nan)
    for k in range(len(y)):
        s = y[max(0, k - n + 1): k + 1]
        if len(s) >= 5:
            tt = np.arange(len(s)) * dt_min
            p[k] = np.polyfit(tt, s, 1)[0]
        else:
            p[k] = 0.0
    return p
