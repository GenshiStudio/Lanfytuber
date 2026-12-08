# Lanfytuber

**Lanfytuber** es un PNGTuber ultraligero y reactivo al audio, diseñado específicamente para streaming.

> Proyecto abierto a la comunidad. Puedes usarlo, estudiarlo, modificarlo, distribuirlo, hacer forks y enviar pull requests.

## Objetivo principal

Crear un PNGTuber simple, rápido y estable que pueda permanecer activo durante una transmisión sin interferir de manera apreciable con OBS, Blender, herramientas de IA u otras cargas pesadas.

La prioridad del proyecto es el rendimiento:

- interfaz mínima, fluida y sin adornos;
- reacción del personaje al audio en tiempo real;
- renderizado ligero y eficiente;
- separación entre la interfaz de configuración y el runtime de streaming;
- uso mínimo de CPU, GPU, VRAM, RAM y disco;
- estabilidad durante sesiones largas;
- arquitectura sencilla de entender, modificar y extender.

Las funciones visuales más avanzadas se añadirán después de asegurar primero una base rápida, estable y medible.

## Participa

Lanfytuber está pensado como un proyecto comunitario.

Puedes ayudar de muchas formas:

- clonar o descargar el proyecto y probarlo;
- reportar errores mediante Issues;
- proponer ideas o mejoras;
- optimizar rendimiento;
- mejorar compatibilidad con audio, OBS o distintos sistemas;
- crear documentación;
- enviar Pull Requests;
- hacer tu propio fork y llevar el código en la dirección que quieras.

No hace falta pedir permiso para experimentar con el código.

Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para una guía breve antes de enviar cambios.


## Ejecutar la versión de desarrollo

Requiere Python 3.10 o superior.

```bash
git clone https://github.com/GenshiStudio/Lanfytuber.git
cd Lanfytuber
python -m venv .venv
```

Activa el entorno virtual, instala dependencias y ejecuta:

```bash
pip install -r requirements.txt
python -m lanfytuber
```

En Windows puedes iniciar Lanfytuber con doble clic en `Lanfytuber.bat` desde la raíz del repositorio. En el primer arranque, el launcher crea `.venv` e instala automáticamente las dependencias que falten; los siguientes arranques son directos.

La versión actual incluye el **Movement Engine V0.6** sobre el Audio Engine: micrófonos y salidas WASAPI pueden controlar Idle/Talk, y los cambios reales de modo, clip e imagen disparan perfiles de movimiento independientes. Cada perfil guarda intensidad, rebote, squash, inclinación, suavizado y ancla; los impulsos se componen con límites globales y sólo mantienen un timer de ~30 FPS mientras existe movimiento activo.


## Estado

El proyecto se encuentra en desarrollo inicial. La primera meta es construir un núcleo mínimo y extremadamente ligero antes de añadir funciones más complejas.

## Licencia

Lanfytuber se publica bajo la licencia **0BSD (Zero-Clause BSD)**.

En términos prácticos: puedes usar, copiar, modificar y distribuir el código para cualquier propósito, incluso comercial, sin obligación de atribución.

Consulta [LICENSE](LICENSE) para el texto legal completo.

---

# English

**Lanfytuber** is an ultra-lightweight, audio-reactive PNGTuber designed specifically for streaming.

The project is fully open to the community. You are welcome to use it, study it, modify it, distribute it, fork it, test it, report issues, suggest improvements and submit Pull Requests.

Its main goal is simple: provide a responsive PNGTuber runtime with a minimal interface and the smallest practical impact on CPU, GPU, VRAM, RAM and disk activity while streaming.

Lanfytuber is licensed under the **0BSD (Zero-Clause BSD) License**, allowing the code to be used, modified and distributed for virtually any purpose, including commercial use.
