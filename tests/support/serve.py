"""Run the real application against the fake arXiv, for browser tests and manual checks.

uv run python -m tests.support.serve --port 8410 --data /tmp/aplomb-demo
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from aplomb.api import create_app
from aplomb.config import Settings
from aplomb.library import Library
from tests.support.fake_arxiv import FakeArxiv, Paper, scanned, stamped
from tests.support.fake_ollama import FakeOllama
from tests.support.pile import fill
from tests.support.recorded import recorded
from tests.support.tiny_encoder import TINY, FakeHub


def papers() -> list[Paper]:
    return [
        Paper(),
        Paper(arxiv_id="2401.00002", versions=3, title="Marl: A Second Invented Article"),
        Paper(arxiv_id="2401.00003", versions=2, withdrawn=(2,), comment="Withdrawn: invented."),
        Paper(arxiv_id="2401.00004", pdf=None),
        Paper(arxiv_id="2401.00005", pdf=stamped("2401.99999v1")),
        Paper(arxiv_id="2401.00006", pdf=scanned()),
        Paper(arxiv_id="2401.00007", slow=3, title="A Slow Invented Article"),
        Paper(arxiv_id="2401.00008", comment=None, title="An Invented Article Without Comment"),
        Paper(arxiv_id="2401.00009", versions=3, title="An Article With a Late History"),
        Paper(arxiv_id="2401.00010", title="An Article With Its Mark", pdf=stamped("2401.00010v1")),
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8410)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--articles", type=int, default=0, help="articles already imported")
    options = parser.parse_args()
    settings = Settings(data_dir=options.data, arxiv_delay=0)
    if options.articles and not settings.database.exists():
        library = Library(settings)
        fill(library, options.articles)
        library.close()
    writer = FakeOllama()

    def script(prompt: str) -> str:
        # Long enough to see it work, and to cancel it. « lentement » is for what happens meanwhile.
        writer.pace = 0.3 if "lentement" in prompt.lower() else 0.02
        return recorded(prompt)

    writer.script = script
    app = create_app(
        settings,
        FakeArxiv(*papers()),
        model=TINY,
        model_transport=FakeHub(slow=1),
        writer_transport=writer,
    )
    uvicorn.run(app, host="127.0.0.1", port=options.port, log_level="warning")


if __name__ == "__main__":
    main()
