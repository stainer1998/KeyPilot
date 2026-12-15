# KeyPilot — instrucciones para el desarrollo

Gestor de atajos de teclado globales para Windows en Python 3.12 + PySide6 (Qt Widgets).
Paquete `keypilot` en `src/`. Interfaz en español.

## Reglas permanentes

- Toda modificación gráfica respeta el manual de marca. **Consulta `docs/branding/` antes de
  tocar la interfaz** (`KeyPilot_Manual_de_marca.docx`, `brand_identity.png`, `ui_reference.png`).
  Si el manual y la maqueta no coinciden, manda el manual.
- No cambies la identidad corporativa (colores, isotipo, tipografías, eslogan) sin autorización.
- Colores, medidas y tipografías solo en `src/keypilot/ui/themes/tokens.py`. Nada de colores
  literales en widgets ni en la QSS.
- Estilos solo en la plantilla `src/keypilot/ui/themes/style.qss`. No uses `setStyleSheet` en
  widgets: usa propiedades dinámicas (`variant`, `role`, `nav`, `error`) con `style_util.styled()`
  o `set_style_prop()`.
- Mantén PySide6 + Qt Widgets (sin QML). Reutiliza los componentes de `ui/widgets`, `ui/delegates`
  y `ui/dialogs/messages.py` antes de crear otros.
- Interfaz en español, también los botones de los diálogos (usa `messages.confirm/warn/info`;
  los botones estándar de Qt salen en inglés).
- Separación presentación / negocio: `core/`, `config/` y `actions/` no importan nada de `ui/`.
- No introduzcas regresiones en el motor (`core/listener.py`, `core/manager.py`). Mientras la
  ventana está abierta el motor está en pausa; el ciclo lo gestiona `ui/tray.py`.
- No añadas controles sin función real (nada de Perfiles, Automatizaciones ni ajustes ficticios).
- No cambies el formato de `config.json` sin autorización; mantén la compatibilidad con
  configuraciones existentes. Las preferencias de la app van en `settings.json`.
- Recursos separados: `docs/branding/` es material conceptual y **no** se empaqueta;
  `src/keypilot/resources/` es lo que usa la app en ejecución.
- Fuentes e iconos de terceros solo con licencia verificada (las fuentes actuales son OFL 1.1,
  con su licencia junto al `.ttf`). Los iconos SVG son propios.
- Sin commits ni push sin autorización expresa.

## Comandos

```powershell
.venv\Scripts\pytest                         # tests (Qt en modo offscreen, ver tests/conftest.py)
.venv\Scripts\pythonw -m keypilot            # ejecutar
.\build.ps1                                  # dist\KeyPilot.exe
```

## Decisiones de arquitectura

- **Ventana no modal** (`ui/main_window.py`) sobre una copia de la configuración. Emite
  `finished(saved, config)` una sola vez; `tray.py` guarda, aplica y reanuda. Mientras está
  abierta, *Pausar atajos* y *Recargar* de la bandeja se desactivan.
- **Tabla** con `QTableView` + `ShortcutTableModel` + `ShortcutFilterProxy`. Toda acción sobre
  una fila convierte el índice con `mapToSource` (`ShortcutsPage._source_row`).
- **Tema:** `theme_manager.install(app, mode)` registra fuentes, usa el estilo Fusion, crea la
  `QPalette` y la QSS desde los tokens. `tokens()` da la paleta activa a los widgets pintados a
  mano; conecta `current().changed` para repintar al cambiar de tema.
- **Iconos:** SVG con `currentColor`, teñidos al cargar (`resources.icon(name, color, size)`).
- **Versión:** única fuente en `keypilot.__version__` (la leen `pyproject.toml` y el `.exe`).
- **Duplicados:** solo son conflicto entre atajos activos (igual que `Config.conflicts`).

## Añadir un componente gráfico

1. Si necesita un color o medida nuevos, añádelos a `DARK` **y** `LIGHT` en `tokens.py`
   (y a `qss_values` si los usa la QSS).
2. Estilo por QSS con una propiedad dinámica nueva o existente (`role`/`variant`) en `style.qss`.
3. Si se pinta a mano, lee `tokens()` dentro de `paint` y nunca guardes colores en `__init__`.
4. Iconos nuevos: SVG 24×24, trazo 2, `stroke="currentColor"` en `resources/icons/`.
5. Textos en español, nombre accesible (`setAccessibleName`) y tooltip si el control no tiene texto.
6. Revisa el resultado en tema oscuro y claro, a 900×540 y 1200×720 (capturas con `widget.grab()`).
7. Añade tests en `tests/` (los de UI usan el fixture `qapp`).

Más detalle en [docs/design-system.md](docs/design-system.md).
