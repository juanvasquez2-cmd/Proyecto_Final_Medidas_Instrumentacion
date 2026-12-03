"""
modelo_proceso.py - Modelo físico simplificado del sistema de extracción.

Calcula, para cada instante, el estado "real" del proceso (lo que los sensores
intentarán medir) en los tres escenarios:

  * normal       : operación estable con pequeñas variaciones aleatorias.
  * filtro       : obstrucción progresiva del filtro F-101.
  * rodamiento   : falla progresiva del rodamiento SNR 6207 del ventilador
                   (defecto en la pista exterior, frecuencia BPFO = 104,57 Hz).

Relaciones físicas usadas
-------------------------
1. Punto de operación ventilador-sistema:
      curva del ventilador  dP_fan = a - b Q^2
      resistencia sistema   dP_sis = (k_ductos + k_filtro) Q^2
   => Q = sqrt( a / (b + k_ductos + k_filtro) )
   Si el filtro se tapa (k_filtro sube) el caudal Q baja y la caída de
   presión en el filtro dP_f = k_filtro Q^2 sube.
2. Potencia en el eje: P = dP_fan * Q / eta_fan. En esta zona de la curva la
   potencia crece con el caudal, por eso con el filtro tapado la potencia y la
   CORRIENTE DEL MOTOR BAJAN (comportamiento típico de ventiladores centrífugos).
3. Corriente: I = sqrt(I_activa^2 + I_reactiva^2), I_activa = P_el / (sqrt(3) V).
4. Falla de rodamiento: cada bola que pasa sobre el defecto de la pista exterior
   produce un impacto. Los impactos se repiten a BPFO = 3,565 fr y excitan una
   resonancia estructural (3,2 kHz); a medida que el defecto crece aparecen
   también componentes en BPFO y sus armónicos dentro de la banda 10-1000 Hz.
   La fricción adicional calienta el rodamiento. 1X se mantiene como componente
   normal de giro.
5. Temperatura del rodamiento: sistema térmico de primer orden (tau = 300 s).
"""
import numpy as np
from . import config as C

ESCENARIOS = {
    "normal": "Operación normal",
    "filtro": "Obstrucción progresiva del filtro",
    "rodamiento": "Falla progresiva del rodamiento",
}


def punto_operacion(k_filtro):
    """Devuelve caudal [m3/s], dP del filtro [Pa], dP del ventilador [Pa] y potencia en el eje [W]."""
    v = C.VENTILADOR
    Q = np.sqrt(v["a_Pa"] / (v["b_Pa_s2_m6"] + C.SISTEMA["k_ductos"] + k_filtro))
    dp_fan = v["a_Pa"] - v["b_Pa_s2_m6"] * Q ** 2
    dp_filtro = k_filtro * Q ** 2
    P_eje = dp_fan * Q / v["eficiencia"]
    return Q, dp_filtro, dp_fan, P_eje


def corriente_motor(P_eje):
    """Corriente de línea RMS a partir de la potencia en el eje."""
    m = C.MOTOR
    P_el = P_eje / m["eficiencia"]
    I_act = P_el / (np.sqrt(3) * m["tension_V"])
    return np.sqrt(I_act ** 2 + m["corriente_reactiva_A"] ** 2)


# Potencia de referencia (filtro limpio) para escalar la temperatura
_, _, _, P_REF = punto_operacion(C.K_FILTRO_0)


def evolucion(escenario, rng):
    """
    Devuelve un diccionario con la evolución temporal "verdadera" del proceso.
    t en minutos, un valor por paso de la HMI (10 s).
    """
    n = int(C.SIM["duracion_min"] * 60 / C.SIM["paso_s"])
    t_min = np.arange(n) * C.SIM["paso_s"] / 60.0
    x = t_min / C.SIM["duracion_min"]            # avance normalizado 0..1

    # --- severidad de cada falla (0 = sin falla) ---
    obstruccion = np.zeros(n)
    falla = np.zeros(n)
    if escenario == "filtro":
        # la resistencia del filtro crece de forma acelerada (la torta de polvo se compacta)
        obstruccion = 3.8 * np.clip((x - 0.05) / 0.95, 0, 1) ** 1.6
    elif escenario == "rodamiento":
        # el defecto de la pista exterior aparece en el minuto 8 y crece (descascarillado)
        falla = np.clip((x - 0.13) / 0.80, 0, 1) ** 1.3

    # pequeñas variaciones aleatorias lentas del proceso (deriva)
    deriva = np.cumsum(rng.normal(0, 0.003, n))
    deriva -= deriva.mean()

    k_f = C.K_FILTRO_0 * (1.0 + obstruccion) * (1.0 + 0.02 * deriva)
    Q, dp_f, dp_fan, P_eje = punto_operacion(k_f)
    I = corriente_motor(P_eje)

    # turbulencia: fluctuación rápida de la presión diferencial (~1 %)
    dp_f = dp_f * (1 + rng.normal(0, 0.01, n))

    # --- temperatura del rodamiento (primer orden) ---
    T_obj = (C.SISTEMA["T_ambiente_C"]
             + C.SISTEMA["dT_rodamiento_C"] * (P_eje / P_REF) ** 0.5
             + 24.0 * falla)                       # fricción del rodamiento dañado
    T = np.empty(n)
    T[0] = T_obj[0]
    a = 1 - np.exp(-C.SIM["paso_s"] / C.SISTEMA["tau_termico_s"])
    for k in range(1, n):
        T[k] = T[k - 1] + a * (T_obj[k] - T[k - 1])

    # --- componentes de vibración (velocidad pico, mm/s) ---
    v1x = 2.0 + rng.normal(0, 0.05, n)                 # giro normal (no cambia con la falla)
    v2x = 0.45 * np.ones(n)
    vbpf = 0.8 * (Q / C.SISTEMA["Q_diseno_m3s"]) ** 2   # pulsación de álabe ∝ caudal^2
    # componentes en BPFO y armónicos (mm/s pico) que crecen con el defecto
    vbpfo = np.outer(falla, [8.0, 5.0, 3.5, 2.5])
    # amplitud de los impactos que excitan la resonancia [g pico]
    impacto_g = 4.0 * falla                             # rodamiento sano: sin impactos
    m_mod = 0.0015 * np.ones(n)                         # modulación residual de la corriente

    return {
        "t_min": t_min, "Q": Q, "dp_filtro": dp_f, "P_eje": P_eje, "I": I, "T": T,
        "v1x": v1x, "v2x": v2x, "vbpf": vbpf, "vbpfo": vbpfo, "impacto_g": impacto_g, "m_mod": m_mod,
        "obstruccion": obstruccion, "falla": falla,
    }
