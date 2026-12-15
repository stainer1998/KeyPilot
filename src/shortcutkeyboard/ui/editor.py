"""Ventana para gestionar los atajos sin editar el JSON a mano."""

from __future__ import annotations

import copy
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from shortcutkeyboard.actions.dispatch import execute
from shortcutkeyboard.config.models import (
    Action,
    CommandAction,
    Config,
    ConfigError,
    Hotkey,
    LaunchAction,
    TextAction,
    UrlAction,
)
from shortcutkeyboard.core.parser import HotkeyParseError, parse

_QT_KEY_NAMES = {"meta": "win", "pgup": "pageup", "pgdown": "pagedown"}


def qt_sequence_to_keys(seq: QKeySequence) -> str:
    """Convierte lo que graba Qt ("Ctrl+Alt+C") a nuestro formato ("ctrl+alt+c")."""
    text = seq.toString(QKeySequence.SequenceFormat.PortableText).split(",")[0].strip()
    if not text:
        return ""
    parts = [_QT_KEY_NAMES.get(p.lower(), p.lower()) for p in text.split("+")]
    return "+".join(parts)


def keys_to_qt_sequence(keys: str) -> QKeySequence:
    reverse = {v: k for k, v in _QT_KEY_NAMES.items()}
    parts = [reverse.get(p, p).capitalize() for p in keys.split("+")]
    return QKeySequence.fromString("+".join(parts), QKeySequence.SequenceFormat.PortableText)


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: gray")
    return label


def _browse_row(line: QLineEdit, on_click) -> QHBoxLayout:
    row = QHBoxLayout()
    row.addWidget(line)
    b = QPushButton("Examinar…")
    b.clicked.connect(on_click)
    row.addWidget(b)
    return row


# --- un formulario por tipo de acción --------------------------------------
class ActionPage(QWidget):
    action_type: type[Action]

    def load(self, action: Action) -> None: ...

    def build(self) -> Action:
        """Crea la acción a partir del formulario. Lanza ValueError si falta algo."""
        raise NotImplementedError

    def suggested_name(self) -> str:
        return ""


class LaunchPage(ActionPage):
    action_type = LaunchAction
    app_picked = Signal(str)  # nombre de la app elegida de la lista

    def __init__(self) -> None:
        super().__init__()
        self._picked: tuple[str, str] | None = None  # (nombre, target) de la última app elegida
        pick = QPushButton("Elegir de las aplicaciones instaladas…")
        pick.clicked.connect(self._pick_app)
        self.target = QLineEdit()
        self.target.setPlaceholderText("C:\\ruta\\programa.exe  o  shell:AppsFolder\\...")
        self.args = QLineEdit()
        self.args.setPlaceholderText("Opcional")
        self.cwd = QLineEdit()
        self.cwd.setPlaceholderText("Opcional (por defecto, la carpeta del programa)")
        self.focus_existing = QCheckBox("Si ya está abierto, traer su ventana al frente")
        self.focus_existing.setChecked(True)

        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Aplicación:", pick)
        form.addRow("Programa:", _browse_row(self.target, self._browse))
        form.addRow("Argumentos:", self.args)
        form.addRow("Carpeta de trabajo:", self.cwd)
        form.addRow("", self.focus_existing)

    def _pick_app(self) -> None:
        from shortcutkeyboard.ui.app_picker import AppPickerDialog

        dlg = AppPickerDialog(self)
        if not dlg.exec() or dlg.selected is None:
            return
        action = dlg.selected.to_action()
        self.target.setText(action.target)
        self.args.setText(action.args)
        self.cwd.clear()
        self._picked = (dlg.selected.name, action.target)
        self.app_picked.emit(dlg.selected.name)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Elegir programa", "", "Programas (*.exe *.bat *.cmd *.lnk);;Todos (*.*)"
        )
        if path:
            self.target.setText(os.path.normpath(path))

    def load(self, a: LaunchAction) -> None:
        self.target.setText(a.target)
        self.args.setText(a.args)
        self.cwd.setText(a.cwd)
        self.focus_existing.setChecked(a.focus_existing)

    def build(self) -> LaunchAction:
        target = self.target.text().strip()
        if not target:
            raise ValueError("Indica el programa que quieres abrir")
        return LaunchAction(
            target=target,
            args=self.args.text().strip(),
            cwd=self.cwd.text().strip(),
            focus_existing=self.focus_existing.isChecked(),
        )

    def suggested_name(self) -> str:
        target = self.target.text().strip()
        if self._picked and self._picked[1] == target:
            return self._picked[0]
        base = os.path.basename(target)
        return os.path.splitext(base)[0]


class UrlPage(ActionPage):
    action_type = UrlAction

    def __init__(self) -> None:
        super().__init__()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://claude.ai")
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Dirección:", self.url)
        form.addRow("", _hint("Se abre en el navegador predeterminado. Si no pones https:// se añade solo."))

    def load(self, a: UrlAction) -> None:
        self.url.setText(a.url)

    def build(self) -> UrlAction:
        return UrlAction(self.url.text())

    def suggested_name(self) -> str:
        try:
            from urllib.parse import urlparse

            return urlparse(UrlAction(self.url.text()).url).hostname or ""
        except ConfigError:
            return ""


class TextPage(ActionPage):
    action_type = TextAction
    MODES = [("paste", "Pegar (rápido, usa el portapapeles y luego lo restaura)"),
             ("type", "Teclear (más lento, para sitios donde no se puede pegar)")]

    def __init__(self) -> None:
        super().__init__()
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Texto a escribir. Puede tener varias líneas.")
        self.text.setMinimumHeight(110)
        self.mode = QComboBox()
        for value, label in self.MODES:
            self.mode.addItem(label, value)
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Texto:", self.text)
        form.addRow("Modo:", self.mode)
        form.addRow("", _hint("Se escribe en la ventana activa en cuanto sueltas las teclas del atajo."))

    def load(self, a: TextAction) -> None:
        self.text.setPlainText(a.text)
        self.mode.setCurrentIndex(max(0, self.mode.findData(a.mode)))

    def build(self) -> TextAction:
        text = self.text.toPlainText()
        if not text:
            raise ValueError("Escribe el texto")
        return TextAction(text=text, mode=self.mode.currentData())

    def suggested_name(self) -> str:
        first = self.text.toPlainText().strip().splitlines()
        return first[0][:30] if first else ""


class CommandPage(ActionPage):
    action_type = CommandAction

    def __init__(self) -> None:
        super().__init__()
        self.command = QLineEdit()
        self.command.setPlaceholderText('git pull   ·   powershell -File "C:\\scripts\\algo.ps1"')
        self.cwd = QLineEdit()
        self.cwd.setPlaceholderText("Opcional (por defecto, tu carpeta de usuario)")
        self.show_window = QCheckBox("Mostrar consola (se queda abierta para ver la salida)")
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Comando:", self.command)
        form.addRow("Carpeta de trabajo:", _browse_row(self.cwd, self._browse))
        form.addRow("", self.show_window)
        form.addRow("", _hint("Se ejecuta con cmd.exe. Si va oculto y falla, verás un aviso."))

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Carpeta de trabajo")
        if path:
            self.cwd.setText(os.path.normpath(path))

    def load(self, a: CommandAction) -> None:
        self.command.setText(a.command)
        self.cwd.setText(a.cwd)
        self.show_window.setChecked(a.show_window)

    def build(self) -> CommandAction:
        command = self.command.text().strip()
        if not command:
            raise ValueError("Escribe el comando")
        return CommandAction(command=command, cwd=self.cwd.text().strip(), show_window=self.show_window.isChecked())

    def suggested_name(self) -> str:
        return self.command.text().strip()[:30]


# --- diálogo de un atajo -------------------------------------------------
class HotkeyDialog(QDialog):
    """Crear o editar un atajo."""

    def __init__(self, parent: QWidget | None, hotkey: Hotkey | None = None):
        super().__init__(parent)
        self.setWindowTitle("Editar atajo" if hotkey else "Nuevo atajo")
        self.setMinimumWidth(560)

        self.name = QLineEdit()
        self.name.setPlaceholderText("Se rellena solo si lo dejas vacío")
        self.keys = QKeySequenceEdit()
        if hasattr(self.keys, "setMaximumSequenceLength"):
            self.keys.setMaximumSequenceLength(1)
        self.keys_preview = QLabel()
        self.keys_preview.setStyleSheet("color: gray")
        self.enabled = QCheckBox("Activo")
        self.enabled.setChecked(True)

        self.pages: list[ActionPage] = [LaunchPage(), UrlPage(), TextPage(), CommandPage()]
        self.type_combo = QComboBox()
        self.stack = QStackedWidget()
        for page in self.pages:
            self.type_combo.addItem(page.action_type.LABEL, page.action_type.TYPE)
            self.stack.addWidget(page)
        self.type_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.pages[0].app_picked.connect(self._on_app_picked)
        self._auto_name = ""  # último nombre puesto automáticamente

        keys_col = QVBoxLayout()
        keys_col.addWidget(self.keys)
        keys_col.addWidget(self.keys_preview)

        form = QFormLayout()
        form.addRow("Nombre:", self.name)
        form.addRow("Atajo:", keys_col)
        form.addRow("Acción:", self.type_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.stack)
        layout.addWidget(self.enabled)
        layout.addWidget(buttons)

        self.keys.keySequenceChanged.connect(self._update_preview)
        if hotkey:
            self.name.setText(hotkey.name)
            self.keys.setKeySequence(keys_to_qt_sequence(hotkey.keys))
            self.enabled.setChecked(hotkey.enabled)
            idx = self.type_combo.findData(hotkey.action.TYPE)
            self.type_combo.setCurrentIndex(idx)
            self.pages[idx].load(hotkey.action)
        self._update_preview()

    def _on_app_picked(self, name: str) -> None:
        # Rellena el nombre salvo que el usuario haya escrito uno propio.
        current = self.name.text().strip()
        if not current or current == self._auto_name:
            self.name.setText(name)
            self._auto_name = name

    @property
    def page(self) -> ActionPage:
        return self.pages[self.stack.currentIndex()]

    def _update_preview(self) -> None:
        keys = qt_sequence_to_keys(self.keys.keySequence())
        if not keys:
            self.keys_preview.setText("Haz clic y pulsa la combinación")
            return
        try:
            self.keys_preview.setText(f"✓ {parse(keys)}")
        except HotkeyParseError as e:
            self.keys_preview.setText(f"✗ {e}")

    def _accept(self) -> None:
        try:
            self.result_hotkey()
        except ValueError as e:  # incluye HotkeyParseError y ConfigError
            QMessageBox.warning(self, "Atajo no válido", str(e))
            return
        self.accept()

    def result_hotkey(self) -> Hotkey:
        keys = qt_sequence_to_keys(self.keys.keySequence())
        combo = parse(keys)
        action = self.page.build()
        name = self.name.text().strip() or self.page.suggested_name() or str(combo)
        return Hotkey(name=name, keys=str(combo), action=action, enabled=self.enabled.isChecked())


# --- ventana principal ---------------------------------------------------
class EditorWindow(QDialog):
    """Lista de atajos. Devuelve la configuración editada al aceptar."""

    COLUMNS = ["Activo", "Nombre", "Atajo", "Tipo", "Detalle"]
    # Los errores de "Probar" pueden llegar desde otro hilo (comandos ocultos).
    report_error = Signal(str, str)

    def __init__(self, config: Config, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Gestor de atajos")
        self.resize(860, 400)
        self.config = copy.deepcopy(config)
        from shortcutkeyboard.ui.app_picker import prefetch

        prefetch()
        self.report_error.connect(lambda t, m: QMessageBox.warning(self, t, m))

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(len(self.COLUMNS) - 1, QHeaderView.ResizeMode.Stretch)
        self.table.doubleClicked.connect(self._edit)

        buttons = QHBoxLayout()
        for text, slot in [
            ("Añadir", self._add),
            ("Editar", self._edit),
            ("Eliminar", self._delete),
            ("Probar", self._test),
        ]:
            b = QPushButton(text)
            b.clicked.connect(slot)
            buttons.addWidget(b)
        buttons.addStretch()

        bottom = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        bottom.accepted.connect(self._save)
        bottom.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(buttons)
        layout.addWidget(self.table)
        layout.addWidget(_hint("Los atajos están en pausa mientras esta ventana está abierta."))
        layout.addWidget(bottom)
        self._refresh()

    def _refresh(self) -> None:
        self.table.setRowCount(len(self.config.hotkeys))
        for row, h in enumerate(self.config.hotkeys):
            values = ["✓" if h.enabled else "", h.name, h.keys, h.action.LABEL, h.action.describe()]
            for col, v in enumerate(values):
                item = QTableWidgetItem(v)
                if col == 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, item)

    def _selected(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else None

    def _add(self) -> None:
        dlg = HotkeyDialog(self)
        if dlg.exec():
            self.config.hotkeys.append(dlg.result_hotkey())
            self._refresh()

    def _edit(self) -> None:
        row = self._selected()
        if row is None:
            return
        dlg = HotkeyDialog(self, self.config.hotkeys[row])
        if dlg.exec():
            self.config.hotkeys[row] = dlg.result_hotkey()
            self._refresh()

    def _delete(self) -> None:
        row = self._selected()
        if row is None:
            return
        name = self.config.hotkeys[row].name
        if QMessageBox.question(self, "Eliminar", f"¿Eliminar el atajo '{name}'?") == QMessageBox.StandardButton.Yes:
            del self.config.hotkeys[row]
            self._refresh()

    def _test(self) -> None:
        row = self._selected()
        if row is None:
            return
        h = self.config.hotkeys[row]
        if isinstance(h.action, TextAction):
            # Escribiría dentro de esta misma ventana: mejor enseñar qué se escribiría.
            QMessageBox.information(self, h.name, f"Este atajo escribirá:\n\n{h.action.text}")
            return
        try:
            execute(h.action, self.report_error.emit)
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Falló «{h.name}»:\n{e}")

    def _save(self) -> None:
        conflicts = self.config.conflicts()
        if conflicts:
            msg = "\n".join(f"• '{a.name}' y '{b.name}' → {a.keys}" for a, b in conflicts)
            QMessageBox.warning(self, "Atajos repetidos", f"Hay atajos repetidos:\n{msg}")
            return
        self.accept()
