# Sistema de diseño de KeyPilot

Implementación en Qt Widgets del manual de marca (`docs/branding/KeyPilot_Manual_de_marca.docx`).
Fuente de verdad del código: `src/keypilot/ui/themes/tokens.py`.

## Colores

| Token | Oscuro (manual) | Claro (derivado*) | Uso |
|---|---|---|---|
| `primary` | `#10B981` | `#10B981` | Acción principal, interruptor activo, isotipo |
| `primary_hover` | `#34D399` | `#34D399` | Hover del botón principal |
| `primary_pressed` | `#047857` | `#047857` | Botón principal pulsado |
| `accent` | `#6EE7B7` | `#047857` | Anillo de foco |
| `background` | `#111827` | `#F9FAFB` | Fondo de ventana |
| `surface` | `#1F2937` | `#FFFFFF` | Barra lateral, tarjetas, encabezados |
| `surface_alt` | `#18212F` | `#F3F4F6` | Filas alternas |
| `border` | `#374151` | `#E5E7EB` | Bordes |
| `border_strong` | `#4B5563` | `#D1D5DB` | Bordes de campos y teclas |
| `text` | `#F9FAFB` | `#111827` | Texto principal |
| `text_muted` | `#9CA3AF` | `#4B5563` | Texto secundario |
| `text_on_primary` | `#052E24` | `#052E24` | Texto sobre esmeralda |
| `selection` | `#064E3B` | `#D1FAE5` | Fila seleccionada |
| `success` | `#22C55E` | `#15803D` | Estado correcto |
| `warning` | `#F59E0B` | `#B45309` | Aviso |
| `danger` | `#EF4444` | `#DC2626` | Error, acción destructiva |
| `info` | `#38BDF8` | `#0369A1` | Información |
| `disabled` | `#6B7280` | `#9CA3AF` | Controles desactivados, icono en pausa |
| `knob` | `#F9FAFB` | `#FFFFFF` | Círculo del interruptor |

\* El manual solo define el tema oscuro (y Cloud White / Midnight como fondo y texto claros).
La paleta clara está derivada de la misma escala de grises, con los colores de estado
oscurecidos para que el contraste alcance AA sobre blanco. **Queda pendiente de validar por marca.**

Los mensajes de estado nunca dependen solo del color: llevan icono y texto.

## Tipografía

| Familia | Peso | Uso |
|---|---|---|
| Space Grotesk | 700 | Marca (barra lateral, *Acerca de*) |
| Inter | 400 / 500 / 600 | Interfaz |
| JetBrains Mono | 500 | Teclas, comandos, rutas |

Tamaños: 14 px cuerpo, 12 px secundario, 16 px sección, 24 px título, 32 px marca grande.
Alternativas si una fuente no carga: Segoe UI y Consolas. Todas las fuentes van en
`resources/fonts/` con su licencia SIL OFL 1.1.

## Medidas

- Ventana 1200×720 (mínimo 900×540); barra lateral 220 px; margen de contenido 24 px.
- Filas de tabla 48 px; botones y campos 38 px.
- Radios 4 (teclas), 8 (botones, campos), 12 (tarjetas). Espaciado en múltiplos de 4 px.
- Iconos 16 / 20 / 24 px.

## QSS y variantes

Una sola plantilla (`ui/themes/style.qss`) con variables `$token` que se sustituyen con
`string.Template.substitute` (falla si falta alguna). Variantes por propiedad dinámica:

| Propiedad | Valores | Widgets |
|---|---|---|
| `variant` | `primary`, `danger`, `ghost` (por defecto: secundario) | `QPushButton` |
| `role` | `title`, `section`, `subtitle`, `muted`, `small`, `brand`, `brand-hero`, `slogan`, `mono`, `chip`, `status-ok/warn/err/info` | `QLabel` |
| `role` | `sidebar`, `footer`, `card`, `header-tile`, `separator` | `QFrame` |
| `role` | `search`, `mono` | `QLineEdit` |
| `nav` | `true` | Botones de la barra lateral |
| `error` | `true` | Campos con error |

`style_util.styled(widget, role="card")` fija la propiedad; `set_style_prop()` la cambia y
vuelve a aplicar el estilo.

## Componentes

| Componente | Archivo | Notas |
|---|---|---|
| Barra lateral | `ui/widgets/sidebar.py` | Marca, navegación (Atajos, Configuración, Acerca de), versión |
| Interruptor | `ui/widgets/toggle_switch.py` | Widget y función `paint_toggle` que reutiliza el delegado |
| Teclas | `ui/widgets/keycap.py` | `key_labels("ctrl+alt+c")` → `Ctrl + Alt + C`; nombres en español |
| Campo de atajo | `ui/widgets/shortcut_input.py` | Graba, muestra teclas y valida (formato, duplicado activo, en uso en Windows) |
| Delegados | `ui/delegates/` | Interruptor, teclas y etiqueta de tipo para la tabla |
| Modelo y proxy | `ui/models/shortcut_table_model.py` | Búsqueda sin tildes; orden por `SortRole` |
| Diálogo de atajo | `ui/dialogs/shortcut_dialog.py` | Un formulario por tipo de acción |
| Mensajes | `ui/dialogs/messages.py` | Confirmaciones y avisos con botones en español |
| Iconos | `ui/resources.py` | SVG con `currentColor`, caché y alta densidad de píxeles |

## Marca

- **Isotipo** (`resources/branding/isotype.svg`): tecla redondeada con contorno esmeralda y
  flecha ascendente. Es la forma del manual; la maqueta (`ui_reference.png`) muestra un
  triángulo de *play*, pero manda el manual.
- **Icono de la app** (`app_icon.svg`, `app_icon_small.svg` para ≤32 px): baldosa esmeralda con
  la flecha en blanco; gris (`disabled`) cuando los atajos están en pausa.
- `packaging/make_icon.py` genera `app_icon.ico` (16–256 px) para el `.exe`.
- Pendiente: SVG maestro del logotipo horizontal con el texto convertido a trazos. En la app
  se compone con el isotipo y el texto en Space Grotesk.

## Accesibilidad

- Toda acción se puede hacer con teclado. En la tabla: `Intro` edita, `Supr` elimina, `Espacio`
  activa o desactiva y la tecla Menú abre el menú contextual. Anillo de foco en color `accent`.
- Nombres accesibles en controles sin texto (interruptores, buscador, logotipo).
- Contraste: el texto principal sobre `background` y `surface` cumple AA. `text_muted` se usa
  solo para texto secundario.
