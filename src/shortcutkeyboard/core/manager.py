"""Une la configuración, el listener y las acciones. No depende de la interfaz."""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from shortcutkeyboard.actions.dispatch import execute
from shortcutkeyboard.config.models import Config, Hotkey
from shortcutkeyboard.core.listener import Binding, HotkeyListener

log = logging.getLogger(__name__)

ErrorHandler = Callable[[str, str], None]  # (título, mensaje)


class HotkeyManager:
    def __init__(self, on_error: ErrorHandler | None = None):
        self._listener: HotkeyListener | None = None
        self._config = Config()
        self._paused = False
        self._on_error = on_error or (lambda title, msg: log.error("%s: %s", title, msg))
        # Las acciones corren aquí, no en el hilo del listener: así una acción lenta
        # (esperar a soltar teclas, pegar texto...) no bloquea la recepción de atajos.
        # Un solo hilo mantiene el orden si se pulsan varios atajos seguidos.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="action")

    @property
    def config(self) -> Config:
        return self._config

    @property
    def paused(self) -> bool:
        return self._paused

    def apply(self, config: Config) -> list[str]:
        """Activa una configuración nueva. Devuelve una lista de avisos."""
        self._config = config
        return [] if self._paused else self._restart()

    def pause(self) -> None:
        self._paused = True
        self._stop()

    def resume(self) -> list[str]:
        self._paused = False
        return self._restart()

    def shutdown(self) -> None:
        self._stop()
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _stop(self) -> None:
        if self._listener:
            self._listener.stop()
            self._listener = None

    def _restart(self) -> list[str]:
        self._stop()
        warnings = [
            f"'{a.name}' y '{b.name}' usan el mismo atajo ({a.keys}); se ignora '{b.name}'"
            for a, b in self._config.conflicts()
        ]
        bindings, seen = [], set()
        for h in self._config.hotkeys:
            combo = h.combo()
            if not h.enabled or combo in seen:
                continue
            seen.add(combo)
            bindings.append(Binding(combo, self._make_callback(h), h.name))

        self._listener = HotkeyListener(bindings)
        failures = self._listener.start()
        warnings += [f"'{f.binding.label}' ({f.binding.combo}): {f.reason}" for f in failures]
        return warnings

    def _make_callback(self, hotkey: Hotkey) -> Callable[[], None]:
        def run() -> None:
            try:
                execute(hotkey.action, self._on_error)
            except Exception as e:
                log.exception("Falló la acción de '%s'", hotkey.name)
                self._on_error(f"Falló «{hotkey.name}»", str(e))

        def callback() -> None:
            log.info("Atajo pulsado: %s -> %s", hotkey.keys, hotkey.name)
            self._executor.submit(run)

        return callback
