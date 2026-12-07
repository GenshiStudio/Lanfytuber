from __future__ import annotations

import sys
import traceback
from pathlib import Path


CRASH_LOG = Path.cwd() / "lanfytuber_crash.log"


def _show_windows_error(message: str) -> None:
    if sys.platform != "win32":
        return

    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            None,
            message,
            "Lanfytuber - Error de inicio",
            0x00000010,
        )
    except Exception:
        pass


def _write_crash_log(details: str) -> None:
    try:
        CRASH_LOG.write_text(details, encoding="utf-8")
    except OSError:
        pass


def run() -> int:
    try:
        from .app import main

        return main()
    except BaseException:
        details = traceback.format_exc()
        _write_crash_log(details)

        lines = [line.strip() for line in details.splitlines() if line.strip()]
        last_line = lines[-1] if lines else "Error desconocido"

        short_message = (
            "Lanfytuber no pudo iniciar.\n\n"
            f"{last_line}\n\n"
            "Error completo guardado en:\n"
            f"{CRASH_LOG}"
        )

        _show_windows_error(short_message)

        if sys.stderr is not None:
            try:
                sys.stderr.write(details)
                sys.stderr.flush()
            except Exception:
                pass

        return 1
