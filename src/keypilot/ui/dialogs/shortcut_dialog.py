"""Diálogo para crear o editar un atajo, con un formulario por tipo de acción."""

from __future__ import annotations

import os
from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,

    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from keypilot.config.models import (
    Action,
    CommandAction,
    ConfigError,
    Hotkey,
    LaunchAction,
    TextAction,
    UrlAction,
)
from keypilot.core.parser import Combo, parse
from keypilot.ui import resources
from keypilot.ui.dialogs import messages
from keypilot.ui.action_icons import TYPE_ICONS
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import tokens
from keypilot.ui.widgets.shortcut_input import ShortcutInput
from keypilot.ui.widgets.toggle_switch import ToggleSwitch


def _hint(text: str) -> QLabel:
    label = styled(QLabel(text), role="small")
    label.setWordWrap(True)
    return label


def _browse_row(line: QLineEdit, on_click, tooltip: str) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(line, 1)
    b = QPushButton("Examinar…")
    b.setIcon(resources.icon("folder", tokens()["text_muted"], 16))
    b.setToolTip(tooltip)
    b.clicked.connect(on_click)
    row.addWidget(b)
    return row


def _form() -> QFormLayout:
    form = QFormLayout()
    form.setContentsMargins(0, 0, 0, 0)
    form.setHorizontalSpacing(16)
    form.setVerticalSpacing(12)
    return form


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
        pick.setIcon(resources.icon("grid", tokens()["text"], 16))
        pick.clicked.connect(self._pick_app)
        self.target = QLineEdit()
        self.target.setPlaceholderText("C:\\ruta\\programa.exe  o  shell:AppsFolder\\...")
        self.args = QLineEdit()
        self.args.setPlaceholderText("Opcional")
        self.cwd = QLineEdit()
        self.cwd.setPlaceholderText("Opcional (por defecto, la carpeta del programa)")
        self.focus_existing = QCheckBox("Si ya está abierto, traer su ventana al frente")
        self.focus_existing.setChecked(True)

        form = _form()
        form.addRow("Aplicación", pick)
        form.addRow("Programa", _browse_row(self.target, self._browse, "Elegir un programa o archivo"))
        form.addRow("Argumentos", self.args)
        form.addRow("Carpeta de trabajo", self.cwd)
        form.addRow("", self.focus_existing)
        self.setLayout(form)

    def _pick_app(self) -> None:
        from keypilot.ui.dialogs.app_picker import AppPickerDialog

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
            raise ValueError("Indica el programa que quieres abrir.")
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
        return os.path.splitext(os.path.basename(target))[0]


class UrlPage(ActionPage):
    action_type = UrlAction

    def __init__(self) -> None:
        super().__init__()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://claude.ai")
        form = _form()
        form.addRow("Dirección", self.url)
        form.addRow("", _hint("Se abre en el navegador predeterminado. Si no pones https:// se añade solo."))
        self.setLayout(form)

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
    MODES = [
        ("paste", "Pegar (rápido, usa el portapapeles y luego lo restaura)"),
        ("type", "Teclear (más lento, para sitios donde no se puede pegar)"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Texto a escribir. Puede tener varias líneas.")
        self.text.setMinimumHeight(110)
        self.text.setTabChangesFocus(True)  # Tab navega (accesibilidad), no inserta tabulador
        self.mode = QComboBox()
        for value, label in self.MODES:
            self.mode.addItem(label, value)
        form = _form()
        form.addRow("Texto", self.text)
        form.addRow("Modo", self.mode)
        form.addRow("", _hint("Se escribe en la ventana activa en cuanto sueltas las teclas del atajo."))
        self.setLayout(form)

    def load(self, a: TextAction) -> None:
        self.text.setPlainText(a.text)
        self.mode.setCurrentIndex(max(0, self.mode.findData(a.mode)))

    def build(self) -> TextAction:
        text = self.text.toPlainText()
        if not text:
            raise ValueError("Escribe el texto.")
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
        self.command.setProperty("role", "mono")
        self.cwd = QLineEdit()
        self.cwd.setPlaceholderText("Opcional (por defecto, tu carpeta de usuario)")
        self.show_window = QCheckBox("Mostrar consola (se queda abierta para ver la salida)")
        form = _form()
        form.addRow("Comando", self.command)
        form.addRow("Carpeta de trabajo", _browse_row(self.cwd, self._browse, "Elegir la carpeta de trabajo"))
        form.addRow("", self.show_window)
        form.addRow("", _hint("Se ejecuta con cmd.exe. Si va oculto y falla, verás un aviso."))
        self.setLayout(form)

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
            raise ValueError("Escribe el comando.")
        return CommandAction(command=command, cwd=self.cwd.text().strip(), show_window=self.show_window.isChecked())

    def suggested_name(self) -> str:
        return self.command.text().strip()[:30]


# --- diálogo ---------------------------------------------------------------
class ShortcutDialog(QDialog):
    """Crear o editar un atajo. `others`: combinaciones de los demás atajos (duplicados)."""

    def __init__(
        self,
        parent: QWidget | None,
        hotkey: Hotkey | None = None,
        others: dict[Combo, str] | None = None,
        probe: Callable[[Combo], bool] | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Editar atajo" if hotkey else "Nuevo atajo")
        self.setMinimumWidth(600)

        title = styled(QLabel("Editar atajo" if hotkey else "Nuevo atajo"), role="section")
        subtitle = styled(QLabel("Elige una combinación de teclas y qué debe hacer."), role="subtitle")

        self.name = QLineEdit()
        self.name.setPlaceholderText("Se rellena solo si lo dejas vacío")
        self.name.setAccessibleName("Nombre del atajo")
        self.shortcut = ShortcutInput(others=others, probe=probe)
        self.enabled = ToggleSwitch(True, accessible_name="Atajo activo")
        self.enabled_label = styled(QLabel("Activo"), role="muted")
        self.enabled.toggled.connect(lambda on: self.enabled_label.setText("Activo" if on else "Inactivo"))

        self.pages: list[ActionPage] = [LaunchPage(), UrlPage(), TextPage(), CommandPage()]
        self.type_combo = QComboBox()
        self.type_combo.setAccessibleName("Tipo de acción")
        self.stack = QStackedWidget()
        for page in self.pages:
            icon = resources.icon(TYPE_ICONS[page.action_type.TYPE], tokens()["text_muted"], 16)
            self.type_combo.addItem(icon, page.action_type.LABEL, page.action_type.TYPE)
            self.stack.addWidget(page)
        self.type_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.pages[0].app_picked.connect(self._on_app_picked)
        self._auto_name = ""  # último nombre puesto automáticamente

        enabled_row = QHBoxLayout()
        enabled_row.setSpacing(8)
        enabled_row.addWidget(self.enabled)
        enabled_row.addWidget(self.enabled_label)
        enabled_row.addStretch()

        form = _form()
        form.addRow("Nombre", self.name)
        form.addRow("Atajo", self.shortcut)
        form.addRow("Acción", self.type_combo)

        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        ok = styled(QPushButton("Guardar atajo"), variant="primary")
        ok.setIcon(resources.icon("check", tokens()["text_on_primary"], 16))
        ok.setDefault(True)
        ok.clicked.connect(self._accept)
        buttons = QHBoxLayout()
        buttons.addLayout(enabled_row)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(ok)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(T.CONTENT_MARGIN, T.CONTENT_MARGIN, T.CONTENT_MARGIN, T.CONTENT_MARGIN)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addLayout(form)
        layout.addWidget(self.stack)
        layout.addStretch()
        layout.addLayout(buttons)

        if hotkey:
            self.name.setText(hotkey.name)
            self.shortcut.set_keys(hotkey.keys)
            self.enabled.setChecked(hotkey.enabled)
            idx = self.type_combo.findData(hotkey.action.TYPE)
            self.type_combo.setCurrentIndex(idx)
            self.pages[idx].load(hotkey.action)
        # Orden de tabulación coherente: de arriba abajo.
        QWidget.setTabOrder(self.name, self.shortcut.edit)
        QWidget.setTabOrder(self.shortcut.edit, self.shortcut.clear_btn)
        QWidget.setTabOrder(self.shortcut.clear_btn, self.type_combo)
        self.name.setFocus()

    def _on_app_picked(self, name: str) -> None:
        # Rellena el nombre salvo que el usuario haya escrito uno propio.
        current = self.name.text().strip()
        if not current or current == self._auto_name:
            self.name.setText(name)
            self._auto_name = name

    @property
    def page(self) -> ActionPage:
        return self.pages[self.stack.currentIndex()]

    def _accept(self) -> None:
        v = self.shortcut.validation()
        # Un duplicado solo es conflicto si ambos atajos están activos (igual que Config.conflicts).
        duplicate_but_inactive = v.kind == "duplicate" and not self.enabled.isChecked()
        if v.blocking and not duplicate_but_inactive:
            messages.warn(self, "Atajo no válido", v.message)
            self.shortcut.edit.setFocus()
            return
        try:
            self.result_hotkey()
        except ValueError as e:  # incluye HotkeyParseError y ConfigError
            messages.warn(self, "Atajo no válido", str(e))
            return
        self.accept()

    def result_hotkey(self) -> Hotkey:
        combo = parse(self.shortcut.keys())
        action = self.page.build()
        name = self.name.text().strip() or self.page.suggested_name() or str(combo)
        return Hotkey(name=name, keys=str(combo), action=action, enabled=self.enabled.isChecked())
