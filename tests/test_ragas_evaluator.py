from __future__ import annotations

import pytest

from app.api.schemas import ChatResponse
from app.evaluation import ragas_evaluator


def test_ragas_failure_gives_no_substitute_scores(monkeypatch: pytest.MonkeyPatch) -> None:
    def _ragas_fails(**kwargs):
        raise RuntimeError("RAGAS is unavailable")

    monkeypatch.setattr(ragas_evaluator, "evaluate", _ragas_fails)
    monkeypatch.setattr(
        "app.api.routes.query.chat", lambda request: ChatResponse(answer="An answer", sources=[])
    )

    with pytest.raises(RuntimeError, match="RAGAS is unavailable"):
        ragas_evaluator.RAGASEvaluator().evaluate_pipeline(
            questions=["A question?"], ground_truths=["A truth"], collection_name="any"
        )
