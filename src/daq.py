"""
daq.py - Modelo de la tarjeta NI USB-6211 y del acondicionamiento.

Incluye:
  * interferencia de 60 Hz / 180 Hz en modo común y su paso a la entrada según
    el modo de conexión (DIFF con CMRR alto, o NRSE con lazo de tierra);
  * filtro pasa-bajos Sallen-Key (canales 4-20 mA), el mismo que se arma en Proteus;
  * muestreo y cuantización de 16 bits en el rango de entrada elegido.
"""
import numpy as np
from scipy import signal
from . import config as C

# ----------------------- filtro Sallen-Key (ver proteus/) -------------------
R_SK = 10e3        # R1 = R2 = 10 kΩ
C1_SK = 2.2e-6     # condensador de realimentación
C2_SK = 1.0e-6     # condensador a tierra


def sallen_key_tf():
    """Función de transferencia del pasa-bajos Sallen-Key de ganancia unitaria."""
    w0 = 1 / (R_SK * np.sqrt(C1_SK * C2_SK))
    Q = np.sqrt(C1_SK * C2_SK) / (2 * C2_SK)      # R1 = R2
    return signal.TransferFunction([w0 ** 2], [1, w0 / Q, w0 ** 2]), w0 / (2 * np.pi), Q


TF_SK, FC_SK, Q_SK = sallen_key_tf()
_, H60 = signal.freqresp(TF_SK, [2 * np.pi * 60])
ATEN_60 = float(np.abs(H60[0]))                     # ganancia del filtro a 60 Hz
_, H180 = signal.freqresp(TF_SK, [2 * np.pi * 180])
ATEN_180 = float(np.abs(H180[0]))


def interferencia_modo_comun(t, rng):
    f = C.INTERFERENCIA
    ph = rng.uniform(0, 2 * np.pi)
    return (f["Vcm_60Hz_V"] * np.sin(2 * np.pi * 60 * t + ph)
            + f["Vcm_180Hz_V"] * np.sin(2 * np.pi * 180 * t + 3 * ph))


def entrada_daq(v_senal, v_cm, modo):
    """Tensión diferencial que ve el amplificador de la DAQ según el modo."""
    if modo == "DIFF":
        rechazo = 10 ** (-C.DAQ["cmrr_dB"] / 20)       # sólo pasa v_cm / CMRR
        return v_senal + rechazo * v_cm
    if modo == "NRSE":
        # el retorno común (AISENSE) no coincide con la tierra del sensor: lazo de tierra
        return v_senal + C.INTERFERENCIA["fraccion_NRSE"] * v_cm
    raise ValueError(modo)


def cuantizar(v, rango_V, bits=None):
    """Conversión A/D bipolar: recorta al rango y redondea al LSB más cercano."""
    bits = bits or C.DAQ["bits"]
    lsb = 2 * rango_V / 2 ** bits
    codigos = np.clip(np.round(v / lsb), -2 ** (bits - 1), 2 ** (bits - 1) - 1)
    return codigos * lsb


def lsb(rango_V, bits=None):
    return 2 * rango_V / 2 ** (bits or C.DAQ["bits"])


def canal_4_20(mA, rng, modo="DIFF"):
    """
    Canal lento 4-20 mA: corriente del lazo -> shunt 250 Ω -> filtro Sallen-Key
    -> DAQ (25,6 kS/s) -> filtro digital pasa-bajos 2 Hz (sosfiltfilt) -> promedio
    del bloque de 0,5 s (30 ciclos de 60 Hz).
    Devuelve el valor en mA reconstruido por el software.
    """
    from .procesamiento import SOS_LENTO
    fs, Tb = C.SIM["fs_Hz"], C.SIM["bloque_lento_s"]
    t = np.arange(int(fs * Tb)) / fs
    R = C.DAQ["R_shunt_ohm"]
    salida = np.empty(len(mA))
    for k, i_mA in enumerate(mA):
        ph = rng.uniform(0, 2 * np.pi)
        # corriente inducida en el lazo (modo normal) atenuada por el filtro
        i_ind = C.INTERFERENCIA["corriente_inducida_mA"] * (
            ATEN_60 * np.sin(2 * np.pi * 60 * t + ph) + 0.3 * ATEN_180 * np.sin(2 * np.pi * 180 * t + ph))
        v = (i_mA + i_ind) * 1e-3 * R
        v = entrada_daq(v, interferencia_modo_comun(t, rng), modo)
        v = cuantizar(v + rng.normal(0, 100e-6, t.size), C.DAQ["canales"]["PDT-103"]["rango_V"])
        v_f = signal.sosfiltfilt(SOS_LENTO, v, padtype="even", padlen=len(v) - 1)
        salida[k] = v_f.mean() / R * 1e3
    return salida
