# Hybrid RAG and grounded answer engine

## Can an answer survive contradictory source text?

This project indexes 60 disclosed synthetic billing notes containing a superseded instruction, OCR noise and a current signed policy. It uses Ollama `all-minilm` embeddings in Qdrant for dense retrieval, a local BM25 index for keyword retrieval, reciprocal-rank fusion and a case-aware reranker. An answer is an exact source span with byte offsets. If the matching source is not ranked first, the engine abstains.

Run `python data/generate.py`, then run `python bench.py` from this package in a container on the private Compose network with `OLLAMA_URL=http://ollama:11434` and `QDRANT_URL=http://qdrant:6333`. [ARM benchmark](../../artifacts/rag-bench.json): 50 golden questions, dense-only context recall@3 **18%** and answer accuracy **10%**; hybrid reranked context recall@3 and answer accuracy **100%**. All returned answers were literal source spans, and an unsupported case ID caused abstention. Dense-only p95 **19.15 ms**, hybrid p95 **20.53 ms** in this run. API spend was $0; host cost is unpriced.

The corpus is synthetic and its case IDs make keyword reranking unusually effective. These numbers do not establish performance on unstructured client documents. Ingestion of PDFs, cross-tenant index isolation, learned reranking, and a blinded human-graded eval set remain open. The current answers are extractive; no LLM-generated claim is presented without a source span.
