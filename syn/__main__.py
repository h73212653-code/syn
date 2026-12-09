"""Punto de entrada de SYN."""

from __future__ import annotations

import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    if argv is None:
        argv = sys.argv[1:]

    # --check-config valida la configuración sin abrir la interfaz.
    if "--check-config" in argv:
        from .config import check_config

        sys.exit(check_config(argv))

    # --doctor diagnostica el entorno sin abrir la interfaz.
    if "--doctor" in argv:
        from .doctor import run_doctor

        sys.exit(run_doctor(argv))

    from .config import load_config

    config = load_config(argv)

    # textual-image debe sondear la terminal antes de que Textual tome stdin.
    # En Gaming Mode o con --no-covers ni siquiera se importa.
    if config.covers and not config.game_mode:
        from .terminal import prime_terminal_probe

        prime_terminal_probe()

    # Import perezoso: --version, --check-config y la configuración no
    # necesitan cargar la interfaz ni Textual.
    from .app import SynApp

    app = SynApp(config)
    try:
        app.run()
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
