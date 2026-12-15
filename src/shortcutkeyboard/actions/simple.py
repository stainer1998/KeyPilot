"""Acciones 'url', 'text' y 'command'."""

from __future__ import annotations

import logging
import os
import subprocess
import threading
from collections.abc import Callable

from shortcutkeyboard.config.models import CommandAction, TextAction, UrlAction
from shortcutkeyboard.core import input as kb

log = logging.getLogger(__name__)

Report = Callable[[str, str], None]  # (título, mensaje)

CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_CONSOLE = 0x00000010


def run_url(action: UrlAction) -> None:
    log.info("Abriendo URL: %s", action.url)
    os.startfile(action.url)  # type: ignore[attr-defined]


def run_text(action: TextAction) -> None:
    if not kb.wait_modifiers_released():
        log.warning("Las teclas del atajo siguen pulsadas; se escribe igualmente")
    log.info("Escribiendo texto (%d caracteres, modo %s)", len(action.text), action.mode)
    if action.mode == "type":
        kb.type_text(action.text)
    else:
        kb.paste_text(action.text)


def decode_output(data: bytes) -> str:
    """La salida de consola puede venir en UTF-8 (git, python...) o en la página de
    códigos OEM (cmd.exe, p. ej. cp850 en español)."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        import ctypes

        oem = f"cp{ctypes.windll.kernel32.GetOEMCP()}"
        return data.decode(oem, errors="replace")


def command_line(action: CommandAction) -> tuple[str, int]:
    """(línea a ejecutar, flags de creación). Función pura para los tests."""
    # /s: cmd quita solo la primera y la última comilla, así las comillas internas se respetan.
    if action.show_window:
        # /k deja la consola abierta para ver la salida.
        return f'cmd.exe /s /k "{action.command}"', CREATE_NEW_CONSOLE
    return f'cmd.exe /s /c "{action.command}"', CREATE_NO_WINDOW


def run_command(action: CommandAction, report: Report) -> None:
    cmd, flags = command_line(action)
    cwd = os.path.expandvars(action.cwd) if action.cwd else os.path.expanduser("~")
    if not os.path.isdir(cwd):
        raise FileNotFoundError(f"La carpeta de trabajo no existe: {cwd}")
    log.info("Ejecutando: %s (cwd=%s)", cmd, cwd)

    if action.show_window:
        subprocess.Popen(cmd, cwd=cwd, creationflags=flags)
        return

    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    # Esperar en otro hilo: un comando largo no debe bloquear los demás atajos.
    def wait() -> None:
        out, _ = proc.communicate()
        text = decode_output(out).strip() if out else ""
        if proc.returncode == 0:
            log.info("Comando terminado OK: %s", action.command)
        else:
            log.warning("Comando falló (%s): %s\n%s", proc.returncode, action.command, text)
            tail = "\n".join(text.splitlines()[-5:])
            report(f"El comando terminó con error {proc.returncode}", tail or action.command)

    threading.Thread(target=wait, name="command-wait", daemon=True).start()
