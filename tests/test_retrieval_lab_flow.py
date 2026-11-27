import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from dataclasses import replace
import json
import sys
from types import ModuleType, SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.services.documents import document_store
from app.services.evaluation_store import evaluation_store
from app.services.generation import _judge_faithfulness
from app.schemas.retrieval import EvidenceChunk
from app.retrieval.chunking import TextChunk
from app.services.embedding_store import EmbeddingStore, embedding_store
import numpy as np
from app.core.config import settings
from app.ingestion.extract import extract_document
from fastapi import UploadFile
from io import BytesIO


class FakeJudgeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": (
            '```json\n{"claims":['
            '{"claim":"Recall counts relevant passages retrieved.","supported":true,"explanation":"Supported by source."},'
            '{"claim":"Recall measures generation quality.","supported":false,"explanation":"Not in source."}'
            ']}\n```'
        )}}]}


class FakeJudgeClient:
    def __init__(self, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def post(self, *_args, **_kwargs):
        return FakeJudgeResponse()


class FakeProviderResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": json.dumps(self.payload)}}], "usage": {"prompt_tokens": 12, "completion_tokens": 8}}


class FakeAnswerProviderClient:
    def __init__(self, **_kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def post(self, _url, *, json, **_kwargs):
        if json["model"] == "test-judge":
            answer = __import__("json").loads(json["messages"][1]["content"])["answer"]
            return FakeProviderResponse({"claims": [{
                "claim": answer,
                "supported": True,
                "explanation": "The mocked judge verified this against the supplied source.",
            }]})
        prompt = __import__("json").loads(json["messages"][1]["content"])
        source = next((item for item in prompt["evidence"] if "Recall is the fraction" in item["text"]), prompt["evidence"][0])
        quote = next((line.strip() for line in source["text"].splitlines() if line.strip().startswith("Recall is the fraction")), source["text"].splitlines()[0])
        return FakeProviderResponse({"answer": quote, "citations": [{
            "document_id": source["document_id"],
            "chunk_index": source["chunk_index"],
            "quote": quote,
        }]})


class FaithfulnessJudgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_scores_atomic_claim_support(self):
        evidence = [EvidenceChunk(
            document_id="doc-1", filename="guide.md", chunk_index=0,
            text="Recall counts relevant passages retrieved.", score=1,
            start_char=0, end_char=42, section_path=["Metrics"], source_pages=[],
        )]
        with patch("app.services.generation.httpx.AsyncClient", FakeJudgeClient):
            score, claims, latency = await _judge_faithfulness("Recall counts relevant passages retrieved.", evidence, "judge")
        self.assertEqual(score, 0.5)
        self.assertEqual(len(claims), 2)
        self.assertGreaterEqual(latency, 0)


class OcrIngestionTests(unittest.IsolatedAsyncioTestCase):
    async def test_scanned_pdf_page_gets_ocr_text_and_page_span(self):
        class FakePdfPage:
            def extract_text(self):
                return ""

        class FakeRenderedPage:
            def get_pixmap(self, **_kwargs):
                return SimpleNamespace(samples=bytes([0, 0, 0]), height=1, width=1, n=3)

        class FakePdfDocument:
            def __getitem__(self, _index):
                return FakeRenderedPage()

            def close(self):
                return None

        pymupdf_stub = ModuleType("pymupdf")
        pymupdf_stub.open = lambda **_kwargs: FakePdfDocument()
        rapidocr_stub = ModuleType("rapidocr")

        class FakeRapidOCR:
            def __call__(self, _image):
                return SimpleNamespace(txts=["Recall counts relevant passages retrieved."])

        rapidocr_stub.RapidOCR = FakeRapidOCR
        upload = UploadFile(filename="scan.pdf", file=BytesIO(b"fake pdf"))
        with patch("app.ingestion.extract.PdfReader", return_value=SimpleNamespace(pages=[FakePdfPage()])), \
             patch.dict(sys.modules, {"pymupdf": pymupdf_stub, "rapidocr": rapidocr_stub}), \
             patch("app.ingestion.extract.settings", replace(settings, enable_pdf_ocr=True)):
            extracted = await extract_document(upload, b"fake pdf")
        self.assertEqual(extracted.text, "Recall counts relevant passages retrieved.")
        self.assertEqual([span.page_number for span in extracted.page_spans], [1])
        self.assertEqual(extracted.page_spans[0].start_char, 0)


class EmbeddingStoreTests(unittest.TestCase):
    def test_reuses_cache_and_invalidates_changed_chunks(self):
        root = Path(__file__).parent / f".embedding-test-{uuid4()}"
        store = EmbeddingStore(root)

        class Model:
            calls = 0

            def encode(self, texts, **_kwargs):
                self.calls += 1
                return np.array([[float(len(texts)), 1.0]], dtype=np.float32)

        model = Model()
        chunk = TextChunk(0, "recall metric", 0, 13, ("Metrics",), ())
        first = store.get_or_create("doc-1", "test-model", [chunk], model)
        second = store.get_or_create("doc-1", "test-model", [chunk], model)
        self.assertTrue(np.array_equal(first, second))
        self.assertEqual(model.calls, 1)

        changed = TextChunk(0, "updated recall metric", 0, 21, ("Metrics",), ())
        store.get_or_create("doc-1", "test-model", [changed], model)
        self.assertEqual(model.calls, 2)
        for path in sorted(root.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
        root.rmdir()


class RetrievalLabFlowTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent / f".runtime-test-{uuid4()}"
        root.mkdir()
        self.runtime_root = root
        document_store.root = root / "documents"
        evaluation_store.root = root / "evaluations"
        evaluation_store.benchmarks_dir = evaluation_store.root / "benchmarks"
        evaluation_store.runs_dir = evaluation_store.root / "runs"
        embedding_store.root = root / "embeddings"
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        for path in sorted(self.runtime_root.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
        self.runtime_root.rmdir()

    def test_upload_retrieve_save_benchmark_and_list_run(self):
        health = self.client.get("/api/v1/health")
        self.assertEqual(health.status_code, 200)

        content = (
            "# Retrieval Guide\n\n"
            "Recall is the fraction of relevant passages retrieved.\n\n"
            "## Ranking metrics\n"
            "MRR measures the rank of the first relevant passage."
        )
        upload = self.client.post(
            "/api/v1/documents",
            files={"file": ("guide.md", content.encode(), "text/markdown")},
        )
        self.assertEqual(upload.status_code, 201, upload.text)
        document = upload.json()
        self.assertEqual(self.client.get("/api/v1/documents").json()["total"], 1)
        detail = self.client.get(f"/api/v1/documents/{document['id']}").json()

        class TestEncoder:
            def encode(self, texts, **_kwargs):
                return np.array([
                    [1.0, 0.0] if "recall" in text.casefold() else [0.0, 1.0]
                    for text in texts
                ], dtype=np.float32)

        strategies = ["keyword", "vector", "hybrid"]
        with patch("app.retrieval.vector.settings", replace(settings, embedding_provider="local")), \
             patch("app.retrieval.vector._load_model", return_value=TestEncoder()):
            results = [self.client.post(
                "/api/v1/retrieval/search",
                json={"query": "What is recall?", "strategy": strategy, "top_k": 3},
            ) for strategy in strategies]
        for response in results:
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["query"], "What is recall?")
        self.assertEqual([response.json()["strategy"] for response in results], strategies)
        self.assertEqual(results[0].json()["results"][0]["section_path"], ["Retrieval Guide"])

        generation_settings = replace(
            settings, llm_base_url="http://local-test", llm_model="test-generator",
            faithfulness_judge_model="test-judge",
        )
        with patch("app.services.generation.settings", generation_settings), \
             patch("app.services.generation.httpx.AsyncClient", FakeAnswerProviderClient), \
             patch("app.retrieval.vector.settings", replace(settings, embedding_provider="local")), \
             patch("app.retrieval.vector._load_model", return_value=TestEncoder()):
            answer = self.client.post(
                "/api/v1/answers",
                json={"query": "What is recall?", "strategy": "hybrid", "top_k": 3},
            )
        self.assertEqual(answer.status_code, 200, answer.text)
        answer_result = answer.json()
        self.assertTrue(answer_result["citations"][0]["verified"])
        self.assertEqual(answer_result["faithfulness_score"], 1.0)
        self.assertEqual(answer_result["faithfulness_judge_model"], "test-judge")

        start = detail["text"].index("Recall is the fraction")
        quote = "Recall is the fraction of relevant passages retrieved."
        benchmark = self.client.post(
            "/api/v1/evaluation/benchmarks",
            json={
                "name": "API flow benchmark",
                "strategies": strategies,
                "cutoffs": [1, 3],
                "cases": [{
                    "id": "recall-definition",
                    "query": "What is recall?",
                    "relevant_passages": [{
                        "document_id": document["id"],
                        "start_char": start,
                        "end_char": start + len(quote),
                    }],
                }],
            },
        )
        self.assertEqual(benchmark.status_code, 201, benchmark.text)
        benchmark_id = benchmark.json()["id"]
        with patch("app.retrieval.vector.settings", replace(settings, embedding_provider="local")), \
             patch("app.retrieval.vector._load_model", return_value=TestEncoder()):
            run = self.client.post(f"/api/v1/evaluation/benchmarks/{benchmark_id}/run")
        self.assertEqual(run.status_code, 200, run.text)
        run_result = run.json()
        self.assertEqual(run_result["benchmark_id"], benchmark_id)
        self.assertTrue(run_result["run_id"])
        self.assertEqual([result["strategy"] for result in run_result["results"]], strategies)

        history = self.client.get("/api/v1/evaluation/runs?limit=10")
        self.assertEqual(history.status_code, 200, history.text)
        self.assertEqual(history.json()["total"], 1)
        self.assertEqual(history.json()["items"][0]["result"]["run_id"], run_result["run_id"])


if __name__ == "__main__":
    unittest.main()
