"""Native Qt entry point."""
from __future__ import annotations

import argparse
import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from . import __version__
from .ui.main_window import MainWindow


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="firetv-remote-mapper",
        description="Map the Amazon Fire TV remote's buttons to keys, apps, commands and system actions.",
    )
    parser.add_argument("--config", default=None, help="path to config.json")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)

    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    app.setStyle("Fusion")
    app.setApplicationName("Fire TV Remote Mapper")
    app.setApplicationDisplayName("Fire TV Remote Mapper")
    app.setOrganizationName("hackyday")
    app.setApplicationVersion(__version__)

    window = MainWindow(args.config)
    window.show()
    QTimer.singleShot(0, window.start)

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(250)
    ticker.timeout.connect(lambda: None)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())