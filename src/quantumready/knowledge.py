"""Deterministic local BM25 retrieval over reviewed, versioned source summaries."""

from collections import Counter
from hashlib import sha256
from importlib.resources import files
import json
import math
import re

STOP_WORDS = set("a an and are as at be by can do does for from how i in is it me of on or should that the their this to using was what when where which who why with would you your please tell about defines define specifies standard standards purpose used use difference between compare explain summarize".split())


def tokens(text: str) -> list[str]:
    text = text.casefold()
    text = re.sub(r"\bml[ -]?kem\b", "ml-kem", text)
    text = re.sub(r"\bml[ -]?dsa\b", "ml-dsa", text)
    text = re.sub(r"\bslh[ -]?dsa\b", "slh-dsa", text)
    text = re.sub(r"\bfips\s+(20[345])\b", r"fips\1", text)
    return [term for term in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text) if term not in STOP_WORDS]


def load_corpus() -> dict:
    data = files("quantumready").joinpath("data/knowledge.json").read_bytes()
    corpus = json.loads(data)
    corpus["sha256"] = sha256(data).hexdigest()
    return corpus


def retrieve(question: str, limit: int = 4, corpus: dict | None = None) -> dict:
    if not question.strip() or len(question) > 1500:
        raise ValueError("Enter a question between 1 and 1500 characters.")
    if not 1 <= limit <= 5:
        raise ValueError("Retrieval limit must be between 1 and 5.")
    corpus = corpus or load_corpus()
    chunks = []
    for source in corpus["sources"]:
        for passage in source["passages"]:
            chunk = {key: value for key, value in source.items() if key != "passages"}
            chunk.update(passage)
            chunk["source_id"] = source["id"]
            chunk["chunk_id"] = source["id"] + ":" + passage["id"]
            chunk["text_sha256"] = sha256(passage["text"].encode()).hexdigest()
            chunks.append(chunk)
    documents = [Counter(tokens(" ".join([chunk["title"], *chunk["tags"], chunk["text"]]))) for chunk in chunks]
    lengths = [sum(document.values()) for document in documents]
    average = sum(lengths) / len(lengths)
    query = set(tokens(question))
    scored = []
    for chunk, document, length in zip(chunks, documents, lengths):
        score = 0.0
        matched = query.intersection(document)
        for term in matched:
            frequency = document[term]
            document_frequency = sum(term in other for other in documents)
            idf = math.log(1 + (len(documents) - document_frequency + 0.5) / (document_frequency + 0.5))
            score += idf * frequency * 2.5 / (frequency + 1.5 * (0.25 + 0.75 * length / average))
        if score > 0 and len(matched) / max(len(query), 1) >= 0.15:
            scored.append({**chunk, "score": round(score, 4)})
    scored.sort(key=lambda chunk: (-chunk["score"], chunk["chunk_id"]))
    hits = [{**chunk, "citation_id": f"S{index}"} for index, chunk in enumerate(scored[:limit], 1)]
    return {"corpus_version": corpus["version"], "corpus_sha256": corpus["sha256"], "sources": hits}
