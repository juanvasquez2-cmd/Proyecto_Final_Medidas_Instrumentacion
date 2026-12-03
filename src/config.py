"""
config.py - Parámetros del sistema de extracción de aire y de la instrumentación.

Todas las decisiones de diseño del grupo están reunidas aquí para que sea
fácil revisarlas y cambiarlas. Las unidades se indican en cada comentario.
"""
import numpy as np

# ---------------------------------------------------------------------------
# 1. Proceso: motor + ventilador centrífugo + ductos + filtro
# ---------------------------------------------------------------------------
MOTOR = {
    "tag": "M-101",
    "potencia_kW": 7.5,        # potencia nominal
    "tension_V": 440.0,        # tensión de línea (red industrial 60 Hz)
    "frecuencia_Hz": 60.0,
    "polos": 4,
    "velocidad_rpm": 1760.0,   # velocidad nominal (deslizamiento ~2,2 %)
    "corriente_nominal_A": 13.0,
    "eficiencia": 0.90,
    "corriente_reactiva_A": 5.0,   # componente magnetizante (aprox. constante)
}
FR = MOTOR["velocidad_rpm"] / 60.0          # frecuencia de giro 1X [Hz] = 29,33 Hz

VENTILADOR = {
    "tag": "K-101",
    "alabes": 8,               # número de álabes -> frecuencia de paso de álabe
    "a_Pa": 2000.0,            # curva del ventilador: dP = a - b Q^2
    "b_Pa_s2_m6": 55.6,
    "eficiencia": 0.72,
}
BPF = VENTILADOR["alabes"] * FR             # frecuencia de paso de álabes [Hz]

# Rodamiento del ventilador: SNR 6207 (35 x 72 x 17 mm). Factores de frecuencia del
# fabricante (NTN-SNR, por cada Hz de giro): BPFO 3,565; BPFI 5,435; BSF 4,606; FTF 0,396.
RODAMIENTO = {
    "modelo": "SNR 6207",
    "BPFO": 3.565 * FR,        # 104,57 Hz  defecto en pista exterior (falla simulada)
    "BPFI": 5.435 * FR,        # 159,43 Hz
    "BSF": 4.606 * FR,         # 135,11 Hz
    "FTF": 0.396 * FR,         # 11,62 Hz
    "f_resonancia_Hz": 3200.0, # resonancia estructural de la caja excitada por los impactos
    "amortiguamiento": 0.05,
}

SISTEMA = {
    "k_ductos": 150.0,         # pérdidas en ductos: dP = k Q^2   [Pa s^2/m^6]
    "dp_filtro_limpio_Pa": 150.0,   # caída de presión del filtro limpio a caudal de diseño
    "Q_diseno_m3s": 3.0,
    "T_ambiente_C": 30.0,
    "dT_rodamiento_C": 25.0,   # sobretemperatura del rodamiento a carga nominal
    "tau_termico_s": 300.0,    # constante de tiempo térmica del rodamiento
}
K_FILTRO_0 = SISTEMA["dp_filtro_limpio_Pa"] / SISTEMA["Q_diseno_m3s"] ** 2

# ---------------------------------------------------------------------------
# 2. Simulación (tiempo comprimido: 1 h de simulación representa la evolución
#    de la condición; cada paso de la HMI equivale a 10 s)
# ---------------------------------------------------------------------------
SIM = {
    "duracion_min": 60,
    "paso_s": 10,
    "fs_Hz": 25_600,           # frecuencia de muestreo por canal de la DAQ (4 canales = 102,4 kS/s)
    "ventana_s": 2.0,          # ventana de análisis rápido (resolución 0,5 Hz)
    "bloque_lento_s": 0.5,     # bloque de los canales lentos (30 ciclos de 60 Hz) -> filtro digital + promedio
    "semilla": 7,
    "espectro_cada_n_pasos": 30,
}

# ---------------------------------------------------------------------------
# 3. Sensores comerciales (valores de las hojas de datos, ver memoria)
# ---------------------------------------------------------------------------
SENSORES = {
    "VT-101": {
        "variable": "Vibración radial rodamiento lado ventilador",
        "modelo": "PCB Piezotronics 603C01 (ICP) + acondicionador PCB 482C05",
        "sensibilidad_V_g": 0.100,      # nominal 100 mV/g (±10 %)
        "sensibilidad_real_V_g": 0.102, # valor de calibración asumido
        "rango_g": 50.0,
        "f_min_Hz": 0.5, "f_max_Hz": 10_000.0, "f_resonancia_Hz": 25_000.0,
        "ruido_g_rms": 350e-6,          # resolución de banda ancha
        "unidad": "mm/s RMS",
    },
    "IT-102": {
        "variable": "Corriente de fase del motor",
        "modelo": "YHDC SCT-013-030 (30 A / 1 V, burden interno)",
        "relacion_V_A": 1.0 / 30.0,
        "error_ganancia": 0.004,        # dentro de ±1 %
        "rango_A": 30.0,
        "unidad": "A RMS",
    },
    "PDT-103": {
        "variable": "Presión diferencial del filtro F-101",
        "modelo": "Dwyer 616KD-A-13 (0-1250 Pa, ±0,25 % FS, 4-20 mA)",
        "rango_Pa": (0.0, 1250.0),
        "exactitud_FS": 0.0025,
        "tau_s": 0.4,                   # constante de tiempo ADOPTADA para el modelo (la hoja no la da)
        "unidad": "Pa",
    },
    "TT-104": {
        "variable": "Temperatura del rodamiento lado ventilador",
        "modelo": "WIKA TR10-C, Pt100 clase A a 3 hilos + transmisor WIKA T15.H (0-150 °C, 4-20 mA)",
        "rango_C": (0.0, 150.0),
        # Hoja TE 60.03 (vaina cónica forma 3G, en agua): t50 = 11 s, t90 = 25 s.
        # Primer orden: tau = t90 / ln(10) = 10,9 s
        "t90_s": 25.0,
        "tau_s": 25.0 / np.log(10),
        "unidad": "°C",
    },
}

# ---------------------------------------------------------------------------
# 4. Tarjeta de adquisición: NI USB-6211 (16 bits, 250 kS/s agregados)
# ---------------------------------------------------------------------------
DAQ = {
    "modelo": "NI USB-6211",
    "bits": 16,
    "fs_agregada_max": 250_000,
    "cmrr_dB": 90.0,           # orden de magnitud para la serie M (DC-60 Hz)
    "canales": {               # canal, modo, rango de entrada
        "VT-101": {"ai": "AI0", "modo": "DIFF", "rango_V": 5.0},
        "IT-102": {"ai": "AI1", "modo": "DIFF", "rango_V": 1.0},
        "PDT-103": {"ai": "AI2", "modo": "DIFF", "rango_V": 10.0},
        "TT-104": {"ai": "AI3", "modo": "DIFF", "rango_V": 10.0},
    },
    "R_shunt_ohm": 250.0,      # 4-20 mA -> 1-5 V (resistencia de precisión 0,1 %)
}

# ---------------------------------------------------------------------------
# 5. Interferencia industrial: acople de la red de 60 Hz (y su 3er armónico)
#    sobre los cables de señal que corren paralelos a los cables de potencia.
# ---------------------------------------------------------------------------
INTERFERENCIA = {
    "Vcm_60Hz_V": 2.0,         # tensión en modo común inducida
    "Vcm_180Hz_V": 0.5,
    "fraccion_NRSE": 0.005,    # parte que pasa a modo diferencial por lazo de tierra (NRSE)
    "corriente_inducida_mA": 0.4,  # en los lazos 4-20 mA (antes del filtro)
}

# ---------------------------------------------------------------------------
# 6. Umbrales de diagnóstico (advertencia, alarma) y su sustento
# ---------------------------------------------------------------------------
UMBRALES = {
    # ISO 14694, categoría BV-3 (ventiladores industriales, montaje rígido):
    # arranque 4,5 mm/s, alarma 7,1 mm/s, parada 9,0 mm/s RMS
    "VI-101": {"adv": 4.5, "alarma": 7.1, "unidad": "mm/s"},
    # Filtro de bolsa: dP inicial 150 Pa; fabricantes recomiendan cambio a ~450 Pa
    "PDI-103": {"adv": 350.0, "alarma": 450.0, "unidad": "Pa"},
    # Rodamiento con grasa: ambiente + 50 °C como advertencia; 85 °C alarma
    "TI-104": {"adv": 75.0, "alarma": 85.0, "unidad": "°C"},
    # Corriente: sobrecarga respecto a la nominal de placa
    "II-102": {"adv": 1.00 * MOTOR["corriente_nominal_A"],
               "alarma": 1.10 * MOTOR["corriente_nominal_A"], "unidad": "A"},
    # Corriente baja (respecto a la línea base): caudal reducido
    "II-102_baja": 0.95,
    # Bandas laterales f1 ± fr en la corriente (dB respecto a la fundamental), sólo monitoreo
    "bandas_laterales_dB": -50.0,
    # Firma de rodamiento: pico del espectro de envolvente en BPFO sobre el piso de ruido [dB]
    "bpfo_envolvente_dB": 15.0,
    # Curtosis de la aceleración (señal impulsiva). Rodamiento sano ~3
    "curtosis": 4.0,
    # Aumento de temperatura respecto a la línea base que se considera significativo [°C]
    "dT_rodamiento_C": 5.0,
    # Muestras consecutivas necesarias para confirmar un estado (evita disparos falsos)
    "persistencia": 3,
}

# ---------------------------------------------------------------------------
# 7. Severidad de vibración ISO 20816-3:2026, Grupo 3 (P <= 15 kW; motores con
#    altura de eje 56 mm <= H < 160 mm). Motor 7,5 kW, 4 polos, carcasa 132 (H = 132 mm),
#    acoplado al ventilador con acople flexible, soporte rígido.
#    Límites A/B, B/C, C/D en mm/s RMS (10-1000 Hz).
#    PROVISIONAL: confirmar con la Tabla A.3 de la norma (no se tuvo acceso al texto);
#    mientras tanto se usan los mismos valores del Grupo 2 rígido.
# ---------------------------------------------------------------------------
ZONAS_ISO20816 = (1.4, 2.8, 4.5)
