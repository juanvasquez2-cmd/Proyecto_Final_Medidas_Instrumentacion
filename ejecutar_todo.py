"""Ejecuta todo el proyecto en orden: simulación, análisis del canal, incertidumbre y figuras."""
import runpy
from pathlib import Path

raiz = Path(__file__).parent
for script in ("generar_datos.py", "analisis_canal_presion.py", "incertidumbre.py",
               "filtrado_digital.py", "figuras.py", "proteus/esquematico.py"):
    print(f"\n===== {script} =====")
    runpy.run_path(str(raiz / script), run_name="__main__")
print("\nListo. Abra hmi/index.html en el navegador.")
