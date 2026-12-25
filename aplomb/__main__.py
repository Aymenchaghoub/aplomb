"""Start Aplomb: `python -m aplomb`."""

from __future__ import annotations

import argparse

import uvicorn

from aplomb.api import create_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="aplomb", description="Lance Aplomb sur cette machine.")
    parser.add_argument("--port", type=int, default=8400)
    # Inside the container only: Compose publishes the port on 127.0.0.1.
    parser.add_argument("--host", default="127.0.0.1", help=argparse.SUPPRESS)
    options = parser.parse_args()
    print(f"Aplomb : http://127.0.0.1:{options.port}")
    uvicorn.run(
        create_app(),
        host=options.host,
        port=options.port,
        log_level="warning",
        # Then the application stops its own work: import, download, wait for arXiv.
        timeout_graceful_shutdown=2,
    )


if __name__ == "__main__":
    main()
