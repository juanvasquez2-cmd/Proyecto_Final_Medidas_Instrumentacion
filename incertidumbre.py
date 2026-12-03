"""
incertidumbre.py - Estimación de incertidumbre del canal PDT-103 (método GUM).

Medición: dP del filtro = 400 Pa (cerca del umbral de advertencia).
Cadena: Dwyer 616KD-A-13 (0-1250 Pa) -> 4-20 mA -> R 250 Ω ±0,1 % -> NI USB-6211 (±10 V).

Cada fuente se expresa en Pa. Las especificaciones tipo "±a" de las hojas de datos
se tratan como distribuciones rectangulares (u = a/√3); la cuantización como
rectangular de ancho 1 LSB (u = LSB/√12); el ruido como normal (Tipo A).
"""
import json
from pathlib import Path
import numpy as np

FS = 1250.0                    # span del transmisor [Pa]
DP = 400.0                     # punto de medida [Pa]
R = 250.0
PA_POR_V = FS / (16e-3 * R)    # 312,5 Pa/V
V = (4 + 16 * DP / FS) * 1e-3 * R        # 2,28 V en la entrada de la DAQ
LSB = 20 / 2 ** 16

fuentes = [
    # (nombre, semiancho o desviación [Pa], tipo de distribución, divisor)
    ("Exactitud del transmisor (±0,25 % FS)", 0.0025 * FS, "rectangular", np.sqrt(3)),
    ("Efecto térmico (±0,02 % FS/°F, ΔT = ±5 °C = 9 °F)", 0.0002 * 9 * FS, "rectangular", np.sqrt(3)),
    ("Estabilidad (±1 % FS/año, recalibración cada 3 meses)", 0.01 * FS / 4, "rectangular", np.sqrt(3)),
    ("Resistencia shunt 250 Ω (±0,1 %)", 0.001 * V * PA_POR_V, "rectangular", np.sqrt(3)),
    ("Exactitud absoluta DAQ, rango ±10 V (2,69 mV)", 2.69e-3 * PA_POR_V, "rectangular", np.sqrt(3)),
    ("Cuantización 16 bits (1 LSB = 0,305 mV)", LSB * PA_POR_V, "rectangular (ancho 1 LSB)", np.sqrt(12)),
    ("Ruido del transmisor (Tipo A, σ = 0,3 Pa, 1 muestra)", 0.3, "normal", 1.0),
]

filas = []
suma = 0.0
for nombre, a, dist, div in fuentes:
    u = a / div
    suma += u ** 2
    filas.append({"fuente": nombre, "valor_Pa": round(a, 3), "distribucion": dist, "u_Pa": round(u, 3)})
uc = np.sqrt(suma)
U = 2 * uc
for f in filas:
    f["aporte_%"] = round(100 * f["u_Pa"] ** 2 / suma, 1)

res = {"medicion_Pa": DP, "u_combinada_Pa": round(uc, 2), "U_expandida_k2_Pa": round(U, 2),
       "U_relativa_%": round(100 * U / DP, 2), "fuentes": filas}

if __name__ == "__main__":
    for f in filas:
        print(f"{f['fuente']:58s} u = {f['u_Pa']:6.3f} Pa  ({f['aporte_%']:5.1f} %)")
    print(f"\nu_c = {uc:.2f} Pa ;  U (k=2, ~95 %) = ±{U:.1f} Pa  ->  dP = ({DP:.0f} ± {U:.1f}) Pa")
    (Path(__file__).parent / "datos").mkdir(exist_ok=True)
    with open(Path(__file__).parent / "datos" / "incertidumbre_PDT103.json", "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
