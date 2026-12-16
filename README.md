# KeyPilot

Gestor de atajos de teclado globales para Windows. Vive en la bandeja del sistema.

## Uso

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\pythonw -m keypilot   # sin consola
```

La primera vez empieza sin atajos: doble clic en el icono de la bandeja → *Añadir atajo*.
Si vienes de *shortcutkeyboard*, se importan los que tenías.

En los atajos de tipo *Abrir programa*, si la app ya está abierta, el atajo trae su ventana al frente en vez de abrir otra
(si tiene varias, cada pulsación pasa a la siguiente). Se desactiva por atajo con
`"focus_existing": false`.

Menú de la bandeja → *Iniciar con Windows* para que arranque al iniciar sesión
(también en *Configuración*).

## Ventana de KeyPilot

Doble clic en el icono de la bandeja (o menú → *Abrir KeyPilot*). Tiene tres pantallas:

- **Atajos:** tabla con buscador (sin importar tildes ni mayúsculas), ordenación por
  columna, interruptor *Activo* por fila y las acciones *Añadir*, *Editar*, *Eliminar* y
  *Probar*. Teclado: `Intro` edita, `Supr` elimina, `Espacio` activa o desactiva y la tecla
  Menú abre el menú contextual. Los cambios se aplican con **Guardar cambios**; *Cancelar*
  los descarta. Si cierras con la X habiendo cambios, pregunta antes de descartarlos.
- **Configuración:** inicio con Windows, aviso al arrancar, tema (oscuro, claro o según el
  sistema) y acceso a `config.json` y a la carpeta de datos. Se aplica al momento y se
  guarda en `%APPDATA%\KeyPilot\settings.json` (aparte de los atajos).
- **Acerca de:** versión y tecnologías.

Mientras la ventana está abierta los atajos quedan en pausa, para poder grabar
combinaciones que ya están en uso. Al editar un atajo se avisa si la combinación ya la usa
otro atajo activo o si otra aplicación la tiene registrada. `Win+…` no se puede grabar
desde la ventana (Windows abre el menú Inicio): escríbelo en `config.json`.

## Generar el .exe

```powershell
.\build.ps1      # → dist\KeyPilot.exe
```

Genera antes el icono (`resources\branding\app_icon.ico`, 16–256 px, desde los SVG) y la
información de versión del `.exe` (desde `keypilot.__version__`, la única fuente de la versión).

## Elegir una aplicación instalada

Al crear un atajo de tipo *Abrir programa*, el botón
**Elegir de las aplicaciones instaladas…** muestra la misma lista que "Todas las
aplicaciones" del menú Inicio: programas de escritorio, apps de la Microsoft Store,
juegos de Steam y herramientas de Windows. Tiene buscador (sin importar tildes ni
mayúsculas): escribe parte del nombre y pulsa Enter.

Se ocultan desinstaladores, enlaces web y documentación. Si instalas algo nuevo con
la ventana abierta, pulsa *Actualizar lista*.

## Tipos de acción

| `type` | Qué hace | Campos |
|---|---|---|
| `launch` | Abre un programa, documento o app de la Store | `target`, `args`, `cwd`, `focus_existing` |
| `url` | Abre una web en el navegador predeterminado | `url` (si falta `https://`, se añade) |
| `text` | Escribe un texto en la ventana activa | `text`, `mode`: `paste` (por defecto) o `type` |
| `command` | Ejecuta un comando con `cmd.exe` | `command`, `cwd`, `show_window` |

```json
{"name": "Claude web", "keys": "ctrl+alt+shift+w",
 "action": {"type": "url", "url": "claude.ai"}},
{"name": "Firma", "keys": "ctrl+alt+shift+f",
 "action": {"type": "text", "text": "Un saludo,\nJavi", "mode": "paste"}},
{"name": "Git pull", "keys": "ctrl+alt+shift+p",
 "action": {"type": "command", "command": "git pull", "cwd": "E:\\proyecto", "show_window": true}}
```

Notas:
- **text / paste**: pone el texto en el portapapeles, pulsa `Ctrl+V` y restaura lo que había
  (solo si era texto). No queda en el historial de `Win+V`.
- **text / type**: teclea carácter a carácter; sirve donde no se puede pegar. En apps hechas
  con Qt los emojis pueden aparecer desordenados: usa `paste` para ellos.
- En ambos modos el texto se escribe cuando sueltas las teclas del atajo.
- **command** oculto (`show_window: false`): si termina con error, aparece un aviso con las
  últimas líneas de la salida. Con `show_window: true` se abre una consola que queda abierta.

## Configuración

Se pueden cambiar de dos formas:
- **Interfaz:** doble clic en el icono de la bandeja → pantalla *Atajos*.
- **JSON:** menú → *Abrir config.json* (`%APPDATA%\KeyPilot\config.json`). Al guardar se recarga solo.

Log: `%APPDATA%\KeyPilot\app.log`

## Estructura

- `core/parser.py` – `"ctrl+alt+c"` ⇄ modificadores + virtual-key
- `core/listener.py` – `RegisterHotKey` de Windows en un hilo propio
- `core/windows.py` – busca las ventanas de una app y las trae al frente
- `core/autostart.py` – inicio con Windows (`HKCU\...\Run`)
- `core/manager.py` – une configuración, listener y acciones (sin interfaz)
- `core/apps.py` – lista de aplicaciones instaladas (`shell:AppsFolder`)
- `core/input.py` – teclado simulado (`SendInput`) y portapapeles
- `actions/dispatch.py` – ejecuta cualquier tipo de acción
- `actions/launch.py` – abre `.exe`, documentos o apps de la Store (`shell:AppsFolder\...`)
- `actions/simple.py` – acciones `url`, `text` y `command`
- `config/` – modelo y lectura/escritura del JSON; `settings.py` para las preferencias
- `ui/` – bandeja, ventana principal y sistema de diseño (PySide6). Ver
  [docs/design-system.md](docs/design-system.md)
- `resources/` – fuentes (OFL), iconos SVG y marca que usa la app en ejecución

## Tests

```powershell
.venv\Scripts\pytest
```

## Actualizar desde *shortcutkeyboard*

KeyPilot se llamaba antes *shortcutkeyboard*. La primera vez que arranca:
- Copia `%APPDATA%\shortcutkeyboard\config.json` a `%APPDATA%\KeyPilot\` (si aún no hay
  configuración de KeyPilot). La carpeta antigua no se borra.
- Si la versión anterior arrancaba con Windows, sustituye esa entrada por la de KeyPilot.
- Si la versión anterior sigue abierta, pide cerrarla (usarían los mismos atajos).
