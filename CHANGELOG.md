# Registro de cambios

Todos los cambios relevantes de KeyPilot se anotan aquí.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones
siguen el [versionado semántico](https://semver.org/lang/es/):

- **Parche** (1.0.x): arreglos y ajustes pequeños, sin funciones nuevas.
- **Menor** (1.x.0): funciones nuevas que no rompen nada.
- **Mayor** (x.0.0): cambios incompatibles, como un `config.json` que las versiones anteriores no pueden leer.

## [1.0.0] — sin publicar

Primera versión.

### Atajos
- Atajos de teclado globales para Windows, activos desde cualquier aplicación.
- Cuatro tipos de acción:
  - **Abrir programa:** programas, documentos, carpetas y apps de la Microsoft Store. Si la app
    ya está abierta, trae su ventana al frente; con varias ventanas, cada pulsación pasa a la
    siguiente.
  - **Abrir web** en el navegador predeterminado.
  - **Escribir texto** en la ventana activa, pegando o tecleando.
  - **Ejecutar comando** con `cmd.exe`, con o sin ventana. Si un comando oculto falla, muestra
    un aviso con la salida.
- Selector de aplicaciones instaladas: la misma lista que «Todas las aplicaciones» del menú
  Inicio, con buscador.

### Ventana
- Barra lateral con tres pantallas: **Atajos**, **Configuración** y **Acerca de**.
- Tabla de atajos:
  - buscador que ignora tildes y mayúsculas;
  - orden por columna;
  - interruptor *Activo* en cada fila;
  - combinaciones dibujadas como teclas;
  - iconos de cada aplicación.
- Añadir, editar, eliminar (con confirmación) y probar atajos, también con el menú contextual y
  el teclado (`Intro`, `Supr`, `Espacio`).
- Los atajos quedan en pausa mientras la ventana está abierta. Los cambios se aplican con
  *Guardar cambios*. Si cierras con cambios sin guardar, pregunta antes de descartarlos.
- Al grabar una combinación avisa si ya la usa otro atajo activo o si otra aplicación la tiene
  registrada.
- Una instalación nueva empieza sin atajos, con un aviso que explica cómo crear el primero.

### Configuración
- Iniciar con Windows.
- Mostrar u ocultar el aviso al arrancar.
- Tema oscuro, claro o según el sistema.
- Acceso directo a `config.json` y a la carpeta de datos.
- Las preferencias se guardan en `%APPDATA%\KeyPilot\settings.json`, aparte de los atajos.

### Identidad visual
- Colores, tipografías (Space Grotesk, Inter y JetBrains Mono) e isotipo del manual de marca.
- Icono propio en la bandeja (gris cuando los atajos están en pausa) y en el `.exe`.

### Bandeja del sistema
- Menú con *Abrir KeyPilot*, *Abrir config.json*, *Recargar*, *Pausar atajos*,
  *Iniciar con Windows* y *Salir*.
- Si editas `config.json` a mano, se recarga solo. No vuelve a registrar los atajos si el
  contenido no ha cambiado.

### Actualizar desde *shortcutkeyboard*
- KeyPilot se llamaba antes *shortcutkeyboard*. La primera vez que arranca importa su
  configuración y su inicio con Windows.
- Si la versión anterior sigue abierta, pide cerrarla.

[1.0.0]: https://github.com/stainer1998/KeyPilot/tree/main
