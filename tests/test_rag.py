import json
import os
import unittest
from unittest.mock import MagicMock, patch

import httpx

from quantumready.knowledge import load_corpus, retrieve
from quantumready.rag import answer, generate, validate_answer


class RetrievalTests(unittest.TestCase):
    def test_known_questions_rank_expected_source_first(self):
        questions = {
            "Which standard defines ML-KEM?": "fips203",
            "What is ML DSA?": "fips204",
            "Explain SLH-DSA": "fips205",
            "What is FIPS 203?": "fips203",
            "How does cryptographic discovery inventory support migration planning?": "nccoe-migration",
            "What does interoperability benchmarking cover?": "nccoe-migration",
            "SP 800-227 recommendations for KEM implementation": "sp800227",
        }
        for question, expected in questions.items():
            with self.subTest(question=question):
                result = retrieve(question)
                self.assertEqual(result["sources"][0]["source_id"], expected)

    def test_provenance_and_deterministic_ranking(self):
        result = retrieve("ML-KEM")
        self.assertEqual(result, retrieve("ML-KEM"))
        self.assertEqual(len(result["corpus_sha256"]), 64)
        self.assertEqual(len(load_corpus()["sources"]), 5)
        for source in result["sources"]:
            self.assertTrue(source["url"].startswith("https://"))
            self.assertEqual(len(source["text_sha256"]), 64)
            self.assertEqual(source["reviewed_at"], "2026-12-20")

    def test_unrelated_question_does_not_call_provider(self):
        with patch("quantumready.rag.generate") as generation:
            result = answer("What is tomorrow's weather in Lahore?", use_model=True)
        self.assertEqual(result["mode"], "insufficient_evidence")
        self.assertEqual(result["sources"], [])
        generation.assert_not_called()

    def test_question_and_limit_bounds(self):
        for question in ("", " " * 2, "x" * 1501):
            with self.assertRaises(ValueError):
                retrieve(question)
        with self.assertRaises(ValueError):
            retrieve("ML-KEM", limit=100)


class GenerationTests(unittest.TestCase):
    def test_success_uses_only_query_and_public_evidence(self):
        response = httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps({"paragraphs": [{"text": "FIPS 203 specifies ML-KEM.", "source_ids": ["S1"]}]}),
            "reasoning_content": "must never be returned",
        }}]})
        connection = MagicMock()
        connection.__enter__.return_value.post.return_value = response
        with patch.dict(os.environ, {"HF_TOKEN": "test-token", "HF_MODEL": "test-model", "DATABASE_URL": "private-database"}), \
             patch("quantumready.rag.httpx.Client", return_value=connection):
            result = answer("Which standard defines ML-KEM?", use_model=True)
        self.assertEqual(result["mode"], "generated")
        self.assertEqual(result["model"], "test-model")
        request = connection.__enter__.return_value.post.call_args.kwargs
        self.assertEqual(request["headers"]["Authorization"], "Bearer test-token")
        serialized = json.dumps(request["json"])
        self.assertNotIn("private-database", serialized)
        self.assertNotIn("test-token", serialized)
        self.assertNotIn("must never be returned", json.dumps(result))

    def test_missing_token_returns_sources_without_network(self):
        with patch.dict(os.environ, {"HF_TOKEN": ""}), patch("quantumready.rag.httpx.Client") as network:
            result = answer("ML-KEM", use_model=True)
        network.assert_not_called()
        self.assertEqual(result["mode"], "retrieval_only")
        self.assertTrue(result["sources"])

    def test_credit_error_falls_back_without_exposing_response(self):
        connection = MagicMock()
        connection.__enter__.return_value.post.return_value = httpx.Response(402, text="private-upstream-detail")
        with patch.dict(os.environ, {"HF_TOKEN": "test-token"}), \
             patch("quantumready.rag.httpx.Client", return_value=connection):
            result = answer("ML-KEM", use_model=True)
        self.assertEqual(result["mode"], "retrieval_only")
        self.assertIn("credits", result["notice"])
        self.assertNotIn("private-upstream-detail", json.dumps(result))

    def test_missing_or_invented_citation_rejected(self):
        sources = retrieve("ML-KEM")["sources"]
        for refs in ([], ["S999"], [1]):
            with self.assertRaises(ValueError):
                validate_answer({"paragraphs": [{"text": "Claim", "source_ids": refs}]}, sources)

    def test_truncated_answer_falls_back(self):
        connection = MagicMock()
        connection.__enter__.return_value.post.return_value = httpx.Response(200, json={"choices": [{
            "finish_reason": "length", "message": {"content": '{"paragraphs": []}'}}]})
        with patch.dict(os.environ, {"HF_TOKEN": "test-token"}), \
             patch("quantumready.rag.httpx.Client", return_value=connection):
            result = answer("ML-KEM", use_model=True)
        self.assertEqual(result["mode"], "retrieval_only")
        self.assertEqual(result["paragraphs"], [])
