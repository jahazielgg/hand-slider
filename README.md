# Hand Slider

Control de presentaciones mediante gestos de la mano, usando una cámara convencional.

Hand Slider es un experimento de interacción humano-computadora que transforma movimientos de la mano en eventos del escritorio. En lugar de agregar hardware especializado, utiliza landmarks de MediaPipe y reglas temporales para distinguir gestos intencionales de movimientos accidentales.

## Qué implementa

- Seguimiento de manos con MediaPipe y OpenCV.
- Navegación de diapositivas mediante desplazamientos horizontales con dos dedos levantados.
- Control del puntero y gestos de clic.
- Calibración y configuración desde una interfaz de escritorio PySide6.
- Adaptadores de plataforma para Keynote y PowerPoint en macOS, y PowerPoint en Windows.

## Arquitectura

```mermaid
flowchart LR
    A["Cámara"] --> B["MediaPipe / OpenCV"]
    B --> C["Landmarks"]
    C --> D["Detección de gestos"]
    D --> E["Controladores de interacción"]
    E --> F["Adaptador macOS / Windows"]
    F --> G["Presentación / puntero"]
    C --> H["Vista de calibración"]
```

### El problema de los falsos positivos

Una mano que entra en el encuadre o pierde temporalmente seguimiento no debería cambiar de diapositiva. La detección incorpora:

- Estabilización de la pose durante varios frames antes de medir desplazamiento.
- Umbral de desplazamiento relativo al tamaño de la mano.
- Comprobación de dirección horizontal y suavizado temporal.
- Período de gracia de entrada, tolerancia a pérdidas breves de detección y cooldown.

El controlador de plataforma está abstraído de la detección, de modo que los gestos no dependen directamente de las APIs de cada sistema operativo.

## Ejecutar localmente

Requiere Python, una cámara y el archivo de modelo MediaPipe Hand Landmarker compatible (`hand_landmarker.task`), ubicado en la raíz del proyecto. Ejecutar desde esa raíz.

```bash
python -m venv .venv
```

**macOS**

```bash
source .venv/bin/activate
python -m pip install opencv-python numpy mediapipe pyautogui PySide6
python -m hand_slider
```

Concede los permisos de cámara, accesibilidad y automatización que requiera el sistema para controlar aplicaciones.

**Windows (PowerShell)**

```powershell
.venv\Scripts\Activate.ps1
python -m pip install opencv-python numpy mediapipe pywin32 PySide6
python -m hand_slider
```

Para navegación mediante COM, se requiere Microsoft PowerPoint instalado.

## Estructura

| Directorio | Responsabilidad |
| --- | --- |
| `hand_slider/tracking/` | Captura y seguimiento de landmarks |
| `hand_slider/gestures/` | Detección temporal de gestos |
| `hand_slider/controllers/` | Traducción de gestos a eventos del sistema |
| `hand_slider/ui/` | Interfaz y calibración |

## Estado

Prototipo de escritorio. No se reportan benchmarks de latencia ni precisión sin una evaluación reproducible. Las instrucciones de instalación se derivan de la implementación y requieren validación en cada sistema operativo. La licencia de redistribución del modelo de terceros y del código debe verificarse antes de distribuirlo.

[Portafolio del autor](https://jahazielgpz-portfolio.vercel.app/)
