# Sistema virtual de instrumentación y supervisión industrial

**Guía de ejecución y estructura del proyecto**  
**Asignatura:** Medidas e Instrumentación · Ingeniería Eléctrica · Universidad Tecnológica de Pereira

**Integrantes:**  
- Sara Melissa Ortiz Loaiza  
- Juliana Walteros Giraldo  
- Santiago Zapata Aristizabal  
- Andres Juan Vasquez Prado

**HMI en línea:** https://juanvasquez2-cmd.github.io/Proyecto_Final_Medidas_Instrumentacion/hmi/

---

## 1. Descripción general

El proyecto implementa de forma virtual un sistema de instrumentación y supervisión para un extractor de aire industrial. El conjunto está formado por el motor trifásico **M-101** de 7,5 kW, 440 V y 1760 rpm, el ventilador centrífugo **K-101** y el filtro de bolsas **F-101**.

Cuatro variables permiten evaluar el estado de operación del sistema. Las señales son generadas a partir del modelo del proceso, se representan con las características de sensores comerciales, se acondicionan y adquieren mediante una arquitectura basada en la **NI USB-6211**, se procesan en Python y finalmente se presentan en una interfaz HMI tipo SCADA.

| Tag | Variable supervisada | Instrumentación seleccionada |
|---|---|---|
| **VT-101** | Vibración del rodamiento del ventilador | PCB 603C01 + acondicionador PCB 482C05 |
| **IT-102** | Corriente del motor | YHDC SCT-013-030 |
| **PDT-103** | Presión diferencial del filtro | Dwyer 616KD-A-13 |
| **TT-104** | Temperatura del rodamiento | WIKA TR10-C (Pt100 clase A) + WIKA T15.H |

Se reproducen tres condiciones de operación:

1. **Operación normal.**
2. **Obstrucción progresiva del filtro.**
3. **Falla progresiva del rodamiento**, considerando un defecto de pista exterior en un rodamiento SNR 6207 y una frecuencia característica **BPFO = 104,57 Hz**.

---

## 2. Requisitos para ejecutar el proyecto

- **Python 3.9 o superior**.
- Navegador web moderno: Chrome, Edge o Firefox.
- Conexión a Internet solo si el equipo necesita descargar por primera vez las dependencias de Python.
- Proteus 8 Professional únicamente para abrir y revisar las simulaciones analógicas incluidas en la carpeta `proteus/`.

---

## 3. Ejecución paso a paso

### Paso 1. Abrir la carpeta principal

Extraiga completamente el archivo ZIP y abra una terminal dentro de la carpeta:

`Proyecto_Final_Medidas_Instrumentacion/`

No ejecute los archivos directamente desde el ZIP comprimido.

### Paso 2. Instalar las dependencias

Ejecute una sola vez:

```bash
pip install -r requirements.txt
```

### Paso 3. Generar los datos, análisis y figuras

Ejecute:

```bash
python ejecutar_todo.py
```

Este archivo ejecuta la cadena principal del proyecto y actualiza los resultados almacenados en `datos/`, `figuras/` y los datos utilizados por la HMI.

### Paso 4. Abrir la interfaz de supervisión

Abra el archivo:

`hmi/index.html`

Puede abrirse con doble clic en Chrome, Edge o Firefox. La interfaz no requiere un servidor web para su funcionamiento.

### Paso 5. Verificar los tres escenarios

En la HMI:

1. Seleccione uno de los tres escenarios.
2. Pulse **Reproducir**.
3. Observe las tendencias de las cuatro variables y los indicadores de estado.
4. Revise las pestañas **Vista general**, **Detalle y diagnóstico**, **Alarmas** e **Instrumentos**.
5. Verifique que el diagnóstico se obtenga a partir de las mediciones y no del nombre del escenario.

Cada muestra reproducida representa **10 s del proceso simulado**.

---

## 4. Estructura de archivos

| Carpeta / archivo | Función dentro del proyecto |
|---|---|
| `ejecutar_todo.py` | Ejecuta de forma ordenada los módulos principales del proyecto. |
| `generar_datos.py` | Genera los tres escenarios y prepara los datos utilizados por la HMI. |
| `analisis_canal_presion.py` | Evalúa acondicionamiento, interferencia, muestreo y cuantización del canal PDT-103. |
| `incertidumbre.py` | Calcula la incertidumbre del canal PDT-103 mediante el enfoque GUM. |
| `filtrado_digital.py` | Implementa filtros digitales, FFT, ventanas, STFT, métricas y análisis antialias. |
| `figuras.py` | Genera el P&ID y las figuras empleadas en la documentación técnica. |
| `src/` | Contiene configuración, modelo del proceso, sensores, DAQ, procesamiento y diagnóstico. |
| `hmi/` | Contiene la interfaz de supervisión en HTML, CSS y JavaScript, junto con los datos simulados. |
| `proteus/` | Contiene las simulaciones de acondicionamiento analógico, netlists y evidencias en `capturas/`. |
| `datasheets/` | Hojas de datos originales de sensores, acondicionador, DAQ y rodamiento. |
| `datos/` | Resultados numéricos generados por los scripts. |
| `figuras/` | Gráficas y figuras generadas para análisis y documentación. |
| `memoria/` | Memoria técnica IEEE y documento de descripción general del sistema. |
| `requirements.txt` | Lista de dependencias necesarias para ejecutar los scripts de Python. |
| `README.md` / `README.pdf` | Guía rápida de ejecución y organización del proyecto. |

---

## 5. Flujo de información hacia la HMI

El archivo `generar_datos.py` recorre la cadena:

**Proceso → Sensores → Acondicionamiento y DAQ → Procesamiento → Diagnóstico → HMI**

Los resultados se almacenan en `hmi/datos_simulados.js`. La interfaz carga ese archivo y reproduce las muestras de forma secuencial, representando el comportamiento que tendría una adquisición desde la DAQ.

El algoritmo de diagnóstico utiliza únicamente los valores e indicadores calculados a partir de las mediciones. El nombre del escenario se emplea para seleccionar qué conjunto de datos reproducir, pero no como etiqueta directa de la falla.

---

## 6. Archivos de Proteus

La carpeta `proteus/` reúne las evidencias del acondicionamiento analógico. Para revisar una simulación:

1. Abra el archivo de proyecto `.pdsprj` correspondiente en Proteus 8 Professional.
2. Ejecute la simulación con **Play**.
3. Abra el osciloscopio virtual para comparar la señal de entrada y la señal acondicionada.
4. Consulte `proteus/capturas/` para revisar las evidencias guardadas de cada prueba.

Los archivos `.cir` son netlists SPICE de respaldo y describen los componentes y conexiones de los circuitos. No sustituyen al archivo de proyecto `.pdsprj` de Proteus.

---

## 7. Orden recomendado para revisar el proyecto

Para revisar los elementos principales de la entrega y comprender el funcionamiento completo del sistema, se recomienda seguir este orden:

1. **Memoria técnica** (`memoria/Memoria_tecnica.pdf`) - documento oficial del proyecto. Contiene la metodología, selección de instrumentación, cálculos, simulaciones, procesamiento, resultados, criterios de diagnóstico, conclusiones y referencias.
2. **HMI de supervisión** (`hmi/index.html`) - permite visualizar el sistema en funcionamiento, reproducir los tres escenarios, consultar tendencias, alarmas, instrumentos y resultados del diagnóstico.
3. **Descripción general del sistema** (`memoria/Descripcion_general_sistema_instrumentacion_supervision.pdf`) - resumen técnico del funcionamiento, estructura y principales decisiones del proyecto.
4. **Simulaciones de acondicionamiento** (`proteus/`) - contiene los proyectos de Proteus, netlists y las capturas que evidencian el comportamiento de los circuitos analógicos.
5. **Hojas de datos** (`datasheets/`) - documentación original de los sensores, acondicionadores, DAQ y rodamiento utilizados como referencia técnica.
6. **Resultados generados** (`datos/` y `figuras/`) - archivos numéricos, gráficas, espectros y demás evidencias obtenidas durante la simulación y el procesamiento.
7. **Código del proyecto** (`src/` y scripts principales) - permite revisar y reproducir los modelos, el procesamiento, la adquisición virtual y la lógica de diagnóstico.

El archivo `README.pdf` puede utilizarse como guía rápida para ejecutar y ubicar cada componente de la entrega.

