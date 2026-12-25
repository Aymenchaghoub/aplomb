"""RAGAS evaluation runner (Phase 5)."""

from __future__ import annotations

import logging

import pandas as pd
from datasets import Dataset
from langchain_huggingface import HuggingFaceEmbeddings, HuggingFaceEndpoint
from ragas import evaluate
from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness

__all__ = ["RAGASEvaluator"]

logger = logging.getLogger(__name__)


class RAGASEvaluator:
    """Evaluates RAG pipeline using RAGAS."""

    def __init__(
        self,
        llm: HuggingFaceEndpoint | None = None,
        embeddings: HuggingFaceEmbeddings | None = None,
    ) -> None:
        self.llm = llm
        self.embeddings = embeddings

    def evaluate_pipeline(
        self, questions: list[str], ground_truths: list[str], collection_name: str
    ) -> pd.DataFrame:
        """Runs evaluation and returns metrics."""
        from app.api.routes.query import chat
        from app.api.schemas import ChatRequest

        contexts = []
        answers = []

        for q in questions:
            req = ChatRequest(
                question=q, collection_name=collection_name, retriever_type="dense", k=5
            )
            try:
                resp = chat(req)
                ans = resp.answer
                ctx = [str(s.get("page_content", "")) for s in resp.sources] if resp.sources else []
            except Exception:
                logger.exception(f"Chat failed for question: {q}")
                ans = ""
                ctx = []

            answers.append(ans)
            contexts.append(ctx)

        dataset_dict = {
            "question": questions,
            "answer": answers,
            "contexts": contexts,
            "ground_truth": ground_truths,
        }

        dataset = Dataset.from_dict(dataset_dict)
        metrics = [faithfulness, answer_relevancy, context_precision, context_recall]

        # No substitute scores: if the RAGAS run fails, the caller gets the error.
        result = evaluate(
            dataset=dataset,
            metrics=metrics,
            llm=self.llm,
            embeddings=self.embeddings,
        )
        return result.to_pandas()
