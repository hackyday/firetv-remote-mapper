"""Application entry point: start the backend, HTTP server and web UI."""
from __future__ import annotations

import argparse
import signal
import sys
import threading
import time
import webbrowser

from . import __version__
from .server import AppState, serve


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="firetv-remote-mapper",
        description="Map the Amazon Fire TV remote's buttons to keys, apps, commands and system actions.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="address to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8790, help="port to bind (default: 8790)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the web UI")
    parser.add_argument("--config", default=None, help="path to config.json")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)

    def _terminate(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _terminate)

    app = AppState(args.config)
    app.start()

    server = None
    port = args.port
    for offset in range(20):
        try:
            server = serve(app, args.host, args.port + offset)
            port = args.port + offset
            break
        except OSError:
            continue
    if server is None:
        print("error: could not bind a port in range", file=sys.stderr)
        app.stop()
        return 1

    url = f"http://{args.host}:{port}"
    print(f"Fire TV Remote Mapper {__version__}")
    print(f"  UI:      {url}")
    print(f"  config:  {app.config_path}")
    print(f"  backend: {app.backend.name} (platform: {app.platform})")
    print("Press Ctrl+C to quit.", flush=True)

    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        while True:
            time.sleep(0.5)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        try:
            server.shutdown()
        except Exception:
            pass
        app.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())