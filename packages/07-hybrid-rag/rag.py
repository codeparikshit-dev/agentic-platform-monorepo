"""Dense Qdrant retrieval + local BM25 + reciprocal rank fusion and grounded spans."""
import json
import math
import os
import re
from collections import Counter
from pathlib import Path
import urllib.request
import urllib.error

TOKEN = re.compile(r"[a-z0-9]+(?:-[0-9]+)?", re.I)
CASE = re.compile(r"\bBR-\d{3}\b", re.I)

def words(text):
    return TOKEN.findall(text.lower())

def request(url, method="GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"}, method=method), timeout=60) as response:
        return json.load(response)

class HybridRag:
    def __init__(self, documents, ollama=None, qdrant=None, collection="portfolio_rag_v1"):
        self.docs = {d["id"]: d for d in documents}
        self.ollama = (ollama or os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.qdrant = (qdrant or os.getenv("QDRANT_URL", "http://127.0.0.1:6333")).rstrip("/")
        self.collection = collection
        self.counts = {key: Counter(words(doc["text"])) for key, doc in self.docs.items()}
        self.lengths = {key: sum(count.values()) for key, count in self.counts.items()}
        self.avg_length = sum(self.lengths.values()) / len(self.lengths)
        self.df = Counter(word for count in self.counts.values() for word in count)

    def embed(self, texts):
        result = request(self.ollama + "/api/embed", "POST", {"model": "all-minilm", "input": texts})
        return result["embeddings"]

    def index(self):
        vectors = self.embed([doc["text"] for doc in self.docs.values()])
        if len(vectors) != len(self.docs):
            raise RuntimeError("Embedding count mismatch")
        collection_url=f"{self.qdrant}/collections/{self.collection}"
        try:
            existing=request(collection_url)
            actual=existing["result"]["config"]["params"]["vectors"]["size"]
            if actual != len(vectors[0]): raise RuntimeError("Existing vector dimension differs")
        except urllib.error.HTTPError as error:
            if error.code != 404: raise
            request(collection_url, "PUT", {"vectors": {"size": len(vectors[0]), "distance": "Cosine"}})
        points = [{"id": i, "vector": vector, "payload": {"source_id": doc["id"], "tenant": doc["tenant"]}}
                  for i, (doc, vector) in enumerate(zip(self.docs.values(), vectors), 1)]
        request(f"{self.qdrant}/collections/{self.collection}/points?wait=true", "PUT", {"points": points})
        return {"documents": len(points), "dimension": len(vectors[0])}

    def dense(self, query, limit=10):
        vector = self.embed([query])[0]
        result = request(f"{self.qdrant}/collections/{self.collection}/points/query", "POST",
                         {"query": vector, "limit": limit, "with_payload": True,
                          "filter": {"must": [{"key": "tenant", "match": {"value": "portfolio-demo"}}]}})
        return [item["payload"]["source_id"] for item in result["result"]["points"]]

    def bm25(self, query, limit=10):
        terms = words(query)
        n = len(self.docs)
        scores = {}
        for key, count in self.counts.items():
            score = 0.0
            for term in terms:
                tf = count[term]
                if tf:
                    idf = math.log(1 + (n - self.df[term] + 0.5) / (self.df[term] + 0.5))
                    score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * self.lengths[key] / self.avg_length))
            scores[key] = score
        return [key for key, value in sorted(scores.items(), key=lambda pair: (-pair[1], pair[0])) if value > 0][:limit]

    def search(self, query, rerank=True, limit=3):
        dense = self.dense(query, 10)
        if not rerank:
            return dense[:limit]
        sparse = self.bm25(query, 10)
        fused = Counter()
        for ranking in (dense, sparse):
            for rank, key in enumerate(ranking):
                fused[key] += 1 / (60 + rank + 1)
        expected = CASE.search(query)
        query_terms = set(words(query))
        def rerank_score(key):
            doc = self.docs[key]
            overlap = len(query_terms & set(words(doc["text"]))) / max(1, len(query_terms))
            case_match = 1.0 if expected and key.lower() == expected.group().lower() else 0.0
            return fused[key] + 0.03 * overlap + 0.2 * case_match
        return sorted(fused, key=lambda key: (-rerank_score(key), key))[:limit]

    def answer(self, query, rerank=True):
        hits = self.search(query, rerank)
        expected = CASE.search(query)
        if not expected or not hits or hits[0].lower() != expected.group().lower():
            return {"answer": None, "citations": [], "abstained": True, "hits": hits}
        doc = self.docs[hits[0]]
        span = doc["span"]
        start = doc["text"].find(span)
        if start < 0:
            raise RuntimeError("Citation span missing from source")
        return {"answer": span, "citations": [{"source_id": doc["id"], "start": start,
                  "end": start + len(span), "quote": span}], "abstained": False, "hits": hits}

def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]
