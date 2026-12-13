# TextBind Keyboard

Automatizador de textos por atajos de teclado para Windows con panel de configuración, bandeja del sistema (System Tray), inicio automático con Windows, instalador gráfico (`.exe`) y landing page en Next.js + Tailwind CSS.

## Características

- **Atajos globales ilimitados:** Asigna cualquier tecla (`f8`, `num 1`, `insert`) o combinación (`ctrl+alt+1`, `ctrl+shift+g`) a un texto personalizado.
- **Captura rápida de teclas:** Detecta automáticamente la combinación presionada desde el panel.
- **Dos modos de envío:**
  - **Pegar rápido (`Ctrl+V`):** Instantáneo, conserva tildes, `ñ`, emojis y saltos de línea (con opción para restaurar el portapapeles).
  - **Escribir tecla por tecla:** Simula pulsaciones para apps que bloquean `Ctrl+V`.
- **Bandeja del sistema (System Tray):** Al cerrar la ventana (`X`) se minimiza junto al reloj. Desde el menú del ícono puedes abrir el panel, pausar/reanudar atajos o cerrar el proceso.
- **Inicio automático con Windows:** Registro en `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` con `--minimized`.

## Instalación rápida (Windows)

Descarga **`TextBind-Keyboard-Setup.exe`** desde [Releases](https://github.com/Ruiz-RS/TextBind-Keyboard/releases/latest) y ejecuta el asistente.

## Desarrollo y empaquetado desde código fuente

```powershell
# 1. Instalar dependencias de Python
pip install -r requirements.txt pyinstaller

# 2. Ejecutar pruebas unitarias
python -m unittest discover -s tests -v

# 3. Ejecutar en desarrollo
python main.pyw

# 4. Generar TextBindKeyboard.exe y TextBind-Keyboard-Setup.exe
python installer/build_release.py
```

## Sitio web (`website/`)

Landing page en Next.js (App Router) + Tailwind CSS:

```powershell
cd website
npm install
npm run build
```
