"""Smoke test: catalogue matching with embeddings (bge-m3) + reranking (Qwen3-Reranker by default).

Usage: python scripts/smoke/match.py [rerank_model_id]
BAAI/bge-reranker-v2-m3 is NOT on SIE Serverless ("Model not found", checked with list_models on 2026-12-01).
Available rerankers then: Qwen/Qwen3-Reranker-0.6B, Qwen/Qwen3-Reranker-4B, tencent/R3-rerank-0.6b.
"""
import os
import sys

import numpy as np
from dotenv import load_dotenv
from sie_sdk import Item, SIEClient, SIEError

EMBED_MODEL = "BAAI/bge-m3"
DEFAULT_RERANK_MODEL = "Qwen/Qwen3-Reranker-0.6B"
QUERY = "मैंगी बारावाला बॉक्स"

# Sample aliases (synthetic). MAG-12 and MAG-04 are the look-alike pair.
CATALOGUE = {
    "MAG-12": "Maggi 12 wala box",
    "MAG-04": "Maggi 4 pack masala noodles",
    "ATA-AAS-5": "आशीर्वाद आटा 5 किलो",
    "ATA-PIL-5": "Pillsbury chakki atta 5kg",
    "BIS-PAR": "पारले जी बिस्कुट बड़ा पैक",
    "OIL-FOR-1": "Fortune sunflower oil 1 litre",
}


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def cosine_scores(query_vec: np.ndarray, doc_vecs: np.ndarray) -> np.ndarray:
    q = query_vec / np.linalg.norm(query_vec)
    d = doc_vecs / np.linalg.norm(doc_vecs, axis=1, keepdims=True)
    return d @ q


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    rerank_model = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_RERANK_MODEL
    codes = list(CATALOGUE)
    docs = [Item(id=code, text=CATALOGUE[code]) for code in codes]
    client = make_client()
    try:
        doc_results = client.encode(EMBED_MODEL, docs, is_query=False)
        query_result = client.encode(EMBED_MODEL, Item(text=QUERY), is_query=True)

        doc_vecs = np.stack([r["dense"] for r in doc_results])
        sims = cosine_scores(query_result["dense"], doc_vecs)
        order = np.argsort(-sims)

        print(f"Query: {QUERY}\n\nCosine similarity (bge-m3):")
        for i in order:
            print(f"  {sims[i]:.3f}  {codes[i]:<10} {CATALOGUE[codes[i]]}")

        top3 = [docs[i] for i in order[:3]]
        reranked = client.score(rerank_model, query=Item(text=QUERY), items=top3)
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()

    print(f"\nRerank of top 3 ({rerank_model}):")
    for entry in reranked["scores"]:
        code = entry["item_id"]
        print(f"  rank {entry['rank']}  {entry['score']:.3f}  {code:<10} {CATALOGUE.get(code, '?')}")


if __name__ == "__main__":
    main()
