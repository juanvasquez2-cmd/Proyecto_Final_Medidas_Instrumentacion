"""
diagnostico.py - Estados de alarma por variable y diagnóstico del equipo.

Entrada: SOLO indicadores medidos (y la línea base tomada en la puesta en marcha).
Salida : estado de cada instrumento (NORMAL / ADVERTENCIA / ALARMA) y un
         diagnóstico con la acción recomendada para mantenimiento.

Reglas (resumen)
----------------
  R1  dP filtro alta y corriente <= línea base                       -> obstrucción del filtro
  R2  firma de rodamiento (pico BPFO en la envolvente) y además
      vibración alta o curtosis alta; se refuerza con aumento térmico  -> defecto de pista exterior
  R3  vibración alta sin firma de rodamiento                         -> anomalía mecánica no clasificada
  R4  temperatura alta con vibración normal                          -> revisar lubricación
  R5  corriente sobre la nominal                                     -> sobrecarga del motor
  Sin reglas activas                                                 -> operación normal
Un estado sólo se confirma si se mantiene durante 3 muestras seguidas.
"""
from . import config as C

U = C.UMBRALES
NIVEL = {"NORMAL": 0, "ADVERTENCIA": 1, "ALARMA": 2}


def nivel(valor, tag):
    u = U[tag]
    if valor >= u["alarma"]:
        return "ALARMA"
    if valor >= u["adv"]:
        return "ADVERTENCIA"
    return "NORMAL"


class Diagnosticador:
    def __init__(self, linea_base):
        self.base = linea_base            # {"i_rms", "v_rms", "T"}
        self.cont = {}
        self.confirmado = {}

    def _persistir(self, tag, estado):
        """El estado confirmado cambia sólo si el nuevo estado se repite N veces seguidas."""
        previo, n = self.cont.get(tag, (estado, 0))
        n = n + 1 if previo == estado else 1
        self.cont[tag] = (estado, n)
        if n >= U["persistencia"]:
            self.confirmado[tag] = estado
        return self.confirmado.get(tag, "NORMAL")

    def evaluar(self, ind):
        """ind: dict con v_rms, i_rms, dp, T, bpfo_env_db, curtosis."""
        est = {
            "VI-101": self._persistir("VI-101", nivel(ind["v_rms"], "VI-101")),
            "PDI-103": self._persistir("PDI-103", nivel(ind["dp"], "PDI-103")),
            "TI-104": self._persistir("TI-104", nivel(ind["T"], "TI-104")),
            "II-102": self._persistir("II-102", nivel(ind["i_rms"], "II-102")),
        }
        i_rel = ind["i_rms"] / self.base["i_rms"]
        corriente_baja = i_rel < U["II-102_baja"]
        dT = ind["T"] - self.base["T"]
        firma = self._persistir("FIRMA", "SI" if ind["bpfo_env_db"] >= U["bpfo_envolvente_dB"] else "NO") == "SI"
        impulsiva = ind["curtosis"] >= U["curtosis"]

        hallazgos = []
        # R1 - filtro
        if NIVEL[est["PDI-103"]] > 0 and i_rel <= 1.0:
            sev = est["PDI-103"]
            accion = ("Reemplazar el filtro F-101 en la próxima parada; verificar caudal."
                      if sev == "ADVERTENCIA" else
                      "Reemplazar el filtro F-101 lo antes posible: el caudal de extracción está reducido.")
            txt = f"Obstrucción del filtro: dP = {ind['dp']:.0f} Pa, corriente {100*(i_rel-1):+.1f} % vs. línea base"
            if corriente_baja:
                txt += " (menor caudal)"
            hallazgos.append((sev, "FILTRO", txt, accion))
        # R2 / R3 - mecánica
        if firma and (NIVEL[est["VI-101"]] > 0 or impulsiva):
            sev = est["VI-101"] if NIVEL[est["VI-101"]] > 0 else "ADVERTENCIA"
            termico = f"; temperatura +{dT:.1f} °C" if dT >= U["dT_rodamiento_C"] else ""
            txt = (f"Posible defecto de pista exterior del rodamiento: pico BPFO "
                   f"{C.RODAMIENTO['BPFO']:.1f} Hz a {ind['bpfo_env_db']:.0f} dB en la envolvente, "
                   f"curtosis {ind['curtosis']:.1f}, vibración {ind['v_rms']:.1f} mm/s{termico}")
            accion = ("Programar inspección del rodamiento, verificar lubricación y reemplazar si se confirma deterioro."
                      if sev == "ADVERTENCIA" else
                      "Parada programada: reemplazar el rodamiento SNR 6207 y revisar el alojamiento y la lubricación.")
            hallazgos.append((sev, "RODAMIENTO", txt, accion))
        elif NIVEL[est["VI-101"]] > 0:
            hallazgos.append((est["VI-101"], "MECANICA",
                              f"Vibración alta sin firma de rodamiento ({ind['v_rms']:.1f} mm/s)",
                              "Inspeccionar desbalance, holguras y anclajes."))
        # R4 - temperatura
        if NIVEL[est["TI-104"]] > 0 and NIVEL[est["VI-101"]] == 0 and not firma:
            hallazgos.append((est["TI-104"], "TEMPERATURA", f"Rodamiento a {ind['T']:.1f} °C con vibración normal",
                              "Revisar lubricación del rodamiento."))
        # R5 - sobrecarga
        if NIVEL[est["II-102"]] > 0:
            hallazgos.append((est["II-102"], "SOBRECARGA", f"Corriente {ind['i_rms']:.1f} A sobre la nominal",
                              "Verificar carga del ventilador y protección del motor."))

        if not hallazgos:
            diag = {"severidad": "NORMAL", "codigo": "NORMAL",
                    "texto": "Operación normal: todas las variables dentro de rango",
                    "accion": "Continuar con el monitoreo de rutina."}
        else:
            hallazgos.sort(key=lambda h: -NIVEL[h[0]])
            sev, cod, txt, acc = hallazgos[0]
            diag = {"severidad": sev, "codigo": cod, "texto": txt, "accion": acc,
                    "otros": [h[2] for h in hallazgos[1:]]}
        return est, diag
