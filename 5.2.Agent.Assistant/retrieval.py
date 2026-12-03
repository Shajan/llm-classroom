"""
Retrieval: the agent's own knowledge base, stored in Qdrant (a vector database).

Each chunk of text is indexed twice:
  dense  - an OpenAI embedding (same model as 4.1/4.2). Finds text with the
           same MEANING, even with different words ("car" ~ "automobile").
  sparse - BM25 keyword weights. Finds the exact WORDS: names, codes, rare
           terms that embeddings blur ("error E1234").
  hybrid - runs both searches and merges the two ranked lists (RRF: a chunk
           ranked high in either list ends up near the top).

Try the three side by side:
  python 5.2.Agent.Assistant/retrieval.py add 4.1.RAG/docs/handbook.txt
  python 5.2.Agent.Assistant/retrieval.py search "Ledgerly"
"""
import os
import sys
import uuid

from dotenv import load_dotenv
from fastembed import SparseTextEmbedding
from openai import OpenAI
from qdrant_client import QdrantClient, models

COLLECTION = "knowledge"
DENSE_MODEL = "text-embedding-3-small"  # 1536 numbers per text
qdrant = QdrantClient("http://localhost:6333")
bm25 = SparseTextEmbedding("Qdrant/bm25")  # small local model, no API key


def dense_vector(text):
    return OpenAI().embeddings.create(model=DENSE_MODEL, input=text).data[0].embedding


def sparse_vector(text, is_query=False):
    """BM25: a few (word id, weight) pairs instead of 1536 numbers."""
    embedding = next(bm25.query_embed(text) if is_query else bm25.embed([text]))
    return models.SparseVector(indices=embedding.indices.tolist(), values=embedding.values.tolist())


def setup():
    """Create the collection the first time, with one dense and one sparse index."""
    if not qdrant.collection_exists(COLLECTION):
        qdrant.create_collection(
            COLLECTION,
            vectors_config={"dense": models.VectorParams(size=1536, distance=models.Distance.COSINE)},
            # IDF: words that appear in few chunks count more (the "IDF" in BM25)
            sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )


def chunks(text, size=1000):
    """One chunk per paragraph, as in 4.1. Long paragraphs are cut into `size` pieces."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return [p[i:i + size] for p in paragraphs for i in range(0, len(p), size)]


def add(text, source):
    """Store text in the knowledge base. Returns how many chunks were added."""
    setup()
    # The id comes from the text, so adding the same text twice replaces it instead of duplicating it.
    points = [models.PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, source + chunk)),
                                 vector={"dense": dense_vector(chunk), "sparse": sparse_vector(chunk)},
                                 payload={"text": chunk, "source": source})
              for chunk in chunks(text)]
    qdrant.upsert(COLLECTION, points)
    return len(points)


def search(query, mode="hybrid", limit=4):
    """Find the chunks closest to the query. mode: "dense", "sparse" or "hybrid"."""
    setup()
    if mode == "dense":
        hits = qdrant.query_points(COLLECTION, query=dense_vector(query), using="dense", limit=limit)
    elif mode == "sparse":
        hits = qdrant.query_points(COLLECTION, query=sparse_vector(query, is_query=True), using="sparse",
                                   limit=limit)
    else:  # hybrid: run both searches, then merge the two rankings
        both = [models.Prefetch(query=dense_vector(query), using="dense", limit=limit * 2),
                models.Prefetch(query=sparse_vector(query, is_query=True), using="sparse", limit=limit * 2)]
        hits = qdrant.query_points(COLLECTION, prefetch=both,
                                   query=models.FusionQuery(fusion=models.Fusion.RRF), limit=limit)
    return [{"score": round(p.score, 3), "source": p.payload["source"], "text": p.payload["text"]}
            for p in hits.points]


if __name__ == "__main__":
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))
    command, arg = sys.argv[1], sys.argv[2]
    if command == "add":
        print(f"Added {add(open(arg).read(), source=arg)} chunks from {arg}")
    elif command == "search":
        for mode in ["dense", "sparse", "hybrid"]:
            print(f"\n{mode}:")
            for hit in search(arg, mode):
                print(f"  [{hit['score']}] {hit['text'][:70]}...")
