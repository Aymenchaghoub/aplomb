"""An encoder of a few kilobytes, made for the tests, and the site that gives it.

It runs through the same code as the real one: onnxruntime, tokenizers, checked download. It only
knows a few words, and gives the same vector to a French word and to its English translation.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass, field

import httpx
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

from aplomb.encoder import Model, ModelFile

SAME = (
    "limites limitations hand",
    "porte portes gate gates",
    "corpus données meadow parallel",
    "bleu score scores",
    "coût cost training",
    "français french",
    "allemand german",
    "phrases sentences sentence",
    "références fictional",
    "ponctuation punctuation",
)
SIZE = 16


def _tokenizer() -> bytes:
    words = {"[UNK]": 0}
    for number, group in enumerate(SAME, start=1):
        words |= {f"{word}": len(words) + i for i, word in enumerate(group.split())}
        assert number < SIZE
    return json.dumps(
        {
            "version": "1.0",
            "truncation": None,
            "padding": None,
            "added_tokens": [],
            "normalizer": {"type": "Lowercase"},
            "pre_tokenizer": {"type": "Whitespace"},
            "post_processor": None,
            "decoder": None,
            "model": {"type": "WordLevel", "vocab": words, "unk_token": "[UNK]"},
        }
    ).encode()


def _network() -> bytes:
    rows = [np.eye(SIZE)[0] * 0.05]  # an unknown word weighs almost nothing
    for number, group in enumerate(SAME, start=1):
        rows += [np.eye(SIZE)[number]] * len(group.split())
    table = numpy_helper.from_array(np.stack(rows).astype(np.float32), "table")
    graph = helper.make_graph(
        [helper.make_node("Gather", ["table", "input_ids"], ["last_hidden_state"])],
        "tiny",
        [helper.make_tensor_value_info("input_ids", TensorProto.INT64, ["batch", "tokens"])],
        [
            helper.make_tensor_value_info(
                "last_hidden_state", TensorProto.FLOAT, ["batch", "tokens", SIZE]
            )
        ],
        [table],
    )
    network = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    network.ir_version = 9
    onnx.checker.check_model(network)
    return network.SerializeToString()


FILES = {"tokenizer.json": _tokenizer(), "model.onnx": _network()}
TINY = Model(
    name="aplomb/tiny",
    revision="0123456789abcdef",
    licence="AGPL-3.0-only",
    files=tuple(
        ModelFile(name, name, len(content), hashlib.sha256(content).hexdigest())
        for name, content in FILES.items()
    ),
)


@dataclass
class FakeHub(httpx.BaseTransport):
    """Answers like huggingface.co: a redirect to a storage address, then the file."""

    files: dict[str, bytes] = field(default_factory=lambda: dict(FILES))
    storage: str = "https://cdn.hf.co"
    slow: float = 0  # seconds between the two halves of a file
    down: bool = False
    hold: threading.Event | None = None
    requests: list[str] = field(default_factory=list)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(str(request.url))
        if self.down:
            raise httpx.ConnectError("no network", request=request)
        name = request.url.path.rsplit("/", 1)[-1]
        if request.url.host == "huggingface.co":
            return httpx.Response(302, headers={"location": f"{self.storage}/{name}"})
        content = self.files[name]

        def body():
            yield content[: len(content) // 2]
            time.sleep(self.slow)
            if self.hold:
                self.hold.wait(20)
            yield content[len(content) // 2 :]

        return httpx.Response(200, content=body())
