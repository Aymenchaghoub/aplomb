"""A hostile PDF: the reading stops, the application goes on, and nothing else is within reach."""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys
import time
import zlib
from pathlib import Path

import pytest

from aplomb.pdf import reading
from tests.support.app import running
from tests.support.fake_arxiv import FIXTURE_PDF, FakeArxiv, Paper, stamped

SENTENCE = (
    b"BT /F1 9 Tf 72 700 Td (Every value printed on this page was invented for a test.) Tj ET\n"
)
MEGABYTE = 1024**2


def _stream(entries: bytes, content: bytes) -> bytes:
    return b"<<%s/Length %d>>stream\n%s\nendstream" % (entries, len(content), content)


def _pdf(content: bytes, *forms: bytes) -> bytes:
    """One page written by hand, that no library would accept to produce."""
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R>>/XObject<</X 6 0 R>>>>>>",
        content,
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        *forms,
    ]
    body = b"".join(b"%d 0 obj%s endobj\n" % (i, one) for i, one in enumerate(objects, start=1))
    return b"%PDF-1.7\n" + body + b"trailer<</Root 1 0 R>>\n%%EOF"


def endless() -> bytes:
    """Forty drawings that each call the next one twice: 2 to the power 40 steps."""
    form = b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]"
    calls = [
        _stream(form + b"/Resources<</XObject<</X %d 0 R>>>>" % (7 + i), b"/X Do /X Do")
        for i in range(39)
    ]
    return _pdf(_stream(b"", SENTENCE * 4 + b"/X Do"), *calls, _stream(form, b"0 0 1 1 re f"))


def swelling() -> bytes:
    """A small file whose page takes several hundred megabytes once decompressed."""
    packer = zlib.compressobj(9)
    line = b"BT /F1 9 Tf 9 9 Td (abcdefgh) Tj ET\n" * 30000
    page = b"".join(packer.compress(line) for _ in range(400)) + packer.flush()
    return _pdf(_stream(b"/Filter/FlateDecode", page))


def huge_image() -> bytes:
    """An image whose announced size overflows: MuPDF 1.24.11 crashes on it."""
    image = (
        b"/Type/XObject/Subtype/Image/Width 268435456/Height 3/BitsPerComponent 16/ColorSpace"
        b"[/DeviceN[/A]/DeviceGray<</FunctionType 2/Domain[0 1]/N 1>>]"
    )
    draw = SENTENCE * 4 + b"q 400 0 0 400 72 100 cm /X Do Q"
    return _pdf(_stream(b"", draw), _stream(image, b"U" * 200000))


def _goes_on(app) -> None:
    assert app.http.get("/api/health").status_code == 200
    assert app.run("2401.00002")["state"] == "done"


@pytest.mark.parametrize(
    ("pdf", "limits", "code"),
    [
        (endless, {"reading_timeout": 3}, "reading_too_long"),
        (swelling, {"reading_memory": 600 * MEGABYTE}, "unreadable_pdf"),
    ],
)
def test_a_hostile_pdf_does_not_stop_the_application(settings, pdf, limits, code):
    papers = FakeArxiv(Paper(pdf=pdf()), Paper(arxiv_id="2401.00002", pdf=stamped()))
    with running(dataclasses.replace(settings, **limits), papers) as app:
        job = app.run("2401.00001")
        assert (job["state"], job["error"]["code"]) == ("failed", code)
        assert app.articles() == []
        assert app.files() == []
        _goes_on(app)


def test_an_image_that_crashed_the_former_engine_is_harmless(settings):
    with running(settings, FakeArxiv(Paper(pdf=huge_image()))) as app:
        assert app.run("2401.00001")["state"] == "done"


@pytest.mark.parametrize(
    "program",
    [
        "import os; os.abort()",
        "import os; os.write(1, b'{\"page\": 1'); os.abort()",
        "import os\nwhile True: os.write(1, b'x' * 65536)",
    ],
    ids=["crash", "crash in the middle of the answer", "endless answer"],
)
def test_a_crash_of_the_reading_does_not_stop_the_application(settings, monkeypatch, program):
    papers = FakeArxiv(Paper(), Paper(arxiv_id="2401.00002", pdf=stamped()))
    command = reading._command
    with running(settings, papers) as app:
        with monkeypatch.context() as patch:
            broken = [sys.executable, "-c", program]
            patch.setattr(reading, "_command", lambda *a: {**command(*a), "args": broken})
            job = app.run("2401.00001")
        assert (job["state"], job["error"]["code"]) == ("failed", "unreadable_pdf")
        assert app.files() == []
        _goes_on(app)


def test_the_reading_ends_even_without_the_application(tmp_path: Path):
    """If the application is killed, nobody stops the reading: its own limit does."""
    pdf = tmp_path / "endless.pdf"
    pdf.write_bytes(endless())
    command = reading._command(pdf, 400, 2048 * MEGABYTE, timeout=0)
    command["args"][-1] = "2"
    start = time.monotonic()
    assert subprocess.run(**command, timeout=30).returncode < 0
    assert time.monotonic() - start < 20


ATTEMPTS = """
import ctypes, json, os, socket, struct, sys
from pathlib import Path
from aplomb.pdf import reading
from aplomb.pdf.confinement import confine

pdf, other = Path(sys.argv[1]), Path(sys.argv[2])

def queue_signal():
    number = {"x86_64": 129, "aarch64": 138}[os.uname().machine]  # rt_sigqueueinfo
    nothing = struct.pack("iii116x", 0, 0, -1)  # signal 0: only asks whether it is allowed
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.syscall(number, os.getppid(), 0, nothing):
        raise OSError(ctypes.get_errno(), "refused")

attempts = {
    "read this PDF": lambda: pdf.read_bytes(),
    "read another file": lambda: other.read_bytes(),
    "list a folder": lambda: os.listdir(other.parent),
    "change this PDF": lambda: open(pdf, "ab"),
    "empty this PDF": lambda: os.truncate(pdf, 0),
    "create a file": lambda: (other.parent / "new").write_text("x"),
    "delete a file": lambda: other.unlink(),
    "rename a file": lambda: other.rename(other.with_name("moved")),
    "open a connection": lambda: socket.socket(),
    "open a local connection": lambda: socket.socket(socket.AF_UNIX),
    "start a program": lambda: os.execv(sys.executable, [sys.executable, "-V"]),
    "start a process": lambda: os.fork() or os._exit(0),
    "stop the application": lambda: os.kill(os.getppid(), 0),
    "stop the application in another way": queue_signal,
}
missing, done = confine(pdf), []
for name, attempt in attempts.items():
    try:
        attempt()
        done.append(name)
    except OSError:
        pass
print(json.dumps([missing, done]))
"""


def test_a_reading_without_confinement_is_told(tmp_path: Path):
    """Another thread would keep every right: the confinement must not pretend."""
    program = """
import threading, time
from pathlib import Path
from aplomb.pdf.confinement import confine
threading.Thread(target=time.sleep, args=(2,), daemon=True).start()
print(confine(Path("any.pdf")))
"""
    command = reading._command(tmp_path, 400, 2048 * MEGABYTE, timeout=30)
    command["args"] = [sys.executable, "-c", program]
    assert subprocess.run(**command, timeout=30).stdout == b"['files', 'network']\n"


def test_a_stamp_read_without_confinement_is_told_too(tmp_path: Path, monkeypatch, caplog):
    command = reading._command
    program = """print('{"unconfined": ["files"]}'); print('{"stamp": "2401.00001v1"}')"""
    told = [sys.executable, "-c", program]
    monkeypatch.setattr(reading, "_command", lambda *a: {**command(*a), "args": told})
    assert reading.stamp_in_child(tmp_path / "any.pdf", 2048 * MEGABYTE) == "2401.00001v1"
    assert "reading without confinement: files" in caplog.text


def test_the_reading_reaches_nothing_but_the_pdf(tmp_path: Path):
    pdf, other = tmp_path / "article.pdf", tmp_path / "library.sqlite3"
    pdf.write_bytes(FIXTURE_PDF.read_bytes())
    other.write_text("notes")
    command = reading._command(pdf, 400, 2048 * MEGABYTE, timeout=30)
    command["args"] = [sys.executable, "-c", ATTEMPTS, str(pdf), str(other)]
    answer = subprocess.run(**command, check=True, timeout=30)
    assert json.loads(answer.stdout) == [[], ["read this PDF"]]
    assert other.read_text() == "notes"
