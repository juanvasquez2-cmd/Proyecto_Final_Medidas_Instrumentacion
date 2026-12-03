"""
generar_datos.py - Programa principal de la simulación.

Cadena completa para cada escenario:
  modelo del proceso -> sensores -> acondicionamiento + DAQ -> procesamiento
  -> diagnóstico -> archivos para la HMI

Salidas:
  datos/resultados.json      (todos los resultados, para análisis)
  hmi/datos_simulados.js     (los mismos datos como variable JS para la HMI)

Uso:  python generar_datos.py
"""
import json
import time
from pathlib import Path

import numpy as np

from src import config as C
from src import modelo_proceso as MP
from src import sensores as S
from src import daq as D
from src import procesamiento as P
from src.diagnostico import Diagnosticador

RAIZ = Path(__file__).parent


def simular_escenario(nombre, linea_base=None):
    rng = np.random.default_rng(C.SIM["semilla"] + list(MP.ESCENARIOS).index(nombre))
    est = MP.evolucion(nombre, rng)
    n = len(est["t_min"])
    dt = C.SIM["paso_s"]
    fs = C.SIM["fs_Hz"]
    t = np.arange(int(fs * C.SIM["ventana_s"])) / fs

    # ---------- canales lentos: transmisor 4-20 mA -> shunt -> filtro -> DAQ ----------
    mA_dp = D.canal_4_20(S.transmisor_dp(est["dp_filtro"], dt, rng), rng)
    mA_T = D.canal_4_20(S.transmisor_temp(est["T"], dt, rng), rng)
    dp = S.de_mA(mA_dp, C.SENSORES["PDT-103"]["rango_Pa"])
    T = S.de_mA(mA_T, C.SENSORES["TT-104"]["rango_C"])

    # ---------- canales rápidos: vibración y corriente ----------
    v_rms, frac1x, a1x, fr, i_rms, sb, thd, snr_v, snr_i, zona = ([] for _ in range(10))
    a_bpfo, env_db, curt, cresta = ([] for _ in range(4))
    espectros = []
    rv = C.DAQ["canales"]["VT-101"]["rango_V"]
    ri = C.DAQ["canales"]["IT-102"]["rango_V"]
    for k in range(n):
        vcm = D.interferencia_modo_comun(t, rng)
        v_acc = S.sensor_acelerometro(S.aceleracion_real(est, k, t, rng), fs, rng)
        v_acc = D.cuantizar(D.entrada_daq(v_acc, vcm, "DIFF"), rv)
        v_ct = S.sensor_tc(S.corriente_real(est, k, t, rng), rng)
        v_ct = D.cuantizar(D.entrada_daq(v_ct, vcm, "DIFF"), ri)

        iv = P.indicadores_vibracion(v_acc, fs)
        ii = P.indicadores_corriente(v_ct, fs, iv["fr"])
        v_rms.append(iv["v_rms"]); frac1x.append(iv["frac_1x"]); a1x.append(iv["a1x"])
        fr.append(iv["fr"]); i_rms.append(ii["i_rms"]); sb.append(ii["sb_db"]); thd.append(ii["thd"])
        snr_v.append(iv["snr"]); snr_i.append(ii["snr"]); zona.append(iv["zona"])
        a_bpfo.append(iv["a_bpfo"]); env_db.append(iv["bpfo_env_db"]); curt.append(iv["curtosis"]); cresta.append(iv["cresta"])

        if k % C.SIM["espectro_cada_n_pasos"] == 0 or k == n - 1:
            mv = iv["f"] <= 500
            mi = ii["f"] <= 200
            me = iv["f_env"] <= 500
            n100 = int(0.1 * fs)            # 100 ms de señal, 1 de cada 4 muestras
            espectros.append({
                "k": k,
                "vib": np.round(iv["amp"][mv], 3).tolist(),
                "cor": np.round(np.maximum(ii["db"][mi], -100), 1).tolist(),
                "env": np.round(iv["amp_env"][me], 4).tolist(),
                # 100 ms de la aceleración [m/s2] antes y después del filtro digital (para la HMI)
                "a_cruda": np.round(iv["a_cruda"][n100:2 * n100:4], 3).tolist(),
                "a_filt": np.round(iv["a_filt"][n100:2 * n100:4], 3).tolist(),
            })

    if linea_base is None:      # puesta en marcha: 5 min iniciales del escenario normal
        linea_base = {"i_rms": float(np.mean(i_rms[:30])), "v_rms": float(np.mean(v_rms[:30])),
                      "T": float(np.mean(T[:30]))}

    dpdt = P.pendiente(dp, dt / 60)
    dTdt = P.pendiente(T, dt / 60)
    diag = Diagnosticador(linea_base)
    estados, diagnosticos = [], []
    for k in range(n):
        e, d = diag.evaluar({"v_rms": v_rms[k], "i_rms": i_rms[k], "dp": dp[k], "T": T[k],
                             "bpfo_env_db": env_db[k], "curtosis": curt[k]})
        estados.append(e)
        diagnosticos.append(d)

    r = lambda x, d=3: np.round(np.asarray(x, float), d).tolist()
    return {
        "nombre": MP.ESCENARIOS[nombre],
        "t_min": r(est["t_min"], 3),
        "medidas": {"VT-101": r(v_rms), "IT-102": r(i_rms), "PDT-103": r(dp, 1), "TT-104": r(T, 2)},
        "indicadores": {"frac_1x": r(frac1x), "a1x": r(a1x), "fr": r(fr, 2), "sb_db": r(sb, 1),
                        "thd": r(thd, 2), "snr_v": r(snr_v, 1), "snr_i": r(snr_i, 1), "zona": zona,
                        "a_bpfo": r(a_bpfo), "bpfo_env_db": r(env_db, 1), "curtosis": r(curt, 2), "cresta": r(cresta, 2),
                        "dpdt": r(dpdt, 2), "dTdt": r(dTdt, 3)},
        "real": {"Q": r(est["Q"]), "dp": r(est["dp_filtro"], 1), "I": r(est["I"]), "T": r(est["T"], 2)},
        "estados": estados,
        "diagnostico": diagnosticos,
        "espectros": espectros,
    }, linea_base


def main():
    t0 = time.time()
    resultados = {}
    base = None
    for nombre in MP.ESCENARIOS:
        print(f"Simulando escenario '{nombre}' ...")
        resultados[nombre], base = simular_escenario(nombre, base)

    f_vib = np.fft.rfftfreq(int(C.SIM["fs_Hz"] * C.SIM["ventana_s"]), 1 / C.SIM["fs_Hz"])
    meta = {
        "generado": time.strftime("%Y-%m-%d %H:%M"),
        "paso_s": C.SIM["paso_s"],
        "df_Hz": float(f_vib[1]),
        "fr_Hz": C.FR, "bpf_Hz": C.BPF, "f1_Hz": C.MOTOR["frecuencia_Hz"],
        "rodamiento": C.RODAMIENTO, "zonas_iso20816": C.ZONAS_ISO20816,
        "linea_base": base,
        "umbrales": {k: v for k, v in C.UMBRALES.items() if isinstance(v, dict)},
        "sensores": {k: {"modelo": v["modelo"], "variable": v["variable"], "unidad": v["unidad"]}
                     for k, v in C.SENSORES.items()},
        "daq": {"modelo": C.DAQ["modelo"], "canales": C.DAQ["canales"], "fs_Hz": C.SIM["fs_Hz"]},
        "motor": C.MOTOR,
    }
    salida = {"meta": meta, "escenarios": resultados}

    (RAIZ / "datos").mkdir(exist_ok=True)
    with open(RAIZ / "datos" / "resultados.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False)
    with open(RAIZ / "hmi" / "datos_simulados.js", "w", encoding="utf-8") as f:
        f.write("// Archivo generado por generar_datos.py - no editar a mano\n")
        f.write("const DATOS = ")
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    print(f"Listo en {time.time()-t0:.1f} s. Línea base: {base}")
    for nombre, res in resultados.items():
        m = res["medidas"]
        d = res["diagnostico"][-1]
        print(f"  {nombre:11s} fin -> v={m['VT-101'][-1]:.2f} mm/s  I={m['IT-102'][-1]:.2f} A  "
              f"dP={m['PDT-103'][-1]:.0f} Pa  T={m['TT-104'][-1]:.1f} °C  | {d['severidad']}: {d['texto']}")


if __name__ == "__main__":
    main()
