import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.paths import INDEX, POLICIES
from src.retrieval.structured import find_products

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@lru_cache(maxsize=1)
def embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL, device="cpu")


def embed(texts: list[str]) -> np.ndarray:
    return embedding_model().encode(texts, normalize_embeddings=True, convert_to_numpy=True)


def policy_sections(markdown: str) -> list[dict]:
    headings = list(re.finditer(r"^(#{2,3}) (.+)$", markdown, re.M))
    sections = []
    parent = ""
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(markdown)
        body = markdown[heading.end():end].strip()
        title = heading[2]
        if heading[1] == "##":
            parent = title
        if body:
            sections.append({"title": title, "section": parent, "text": body})
    return sections


def build_index(database: Path, policies: Path, destination: Path) -> None:
    products = find_products(database=database)
    sections = policy_sections(policies.read_text(encoding="utf-8"))
    product_texts = [
        f'{p["name"]}. {p["category"]}. {p["description"]}. '
        + json.dumps(p["specs"], ensure_ascii=False)
        for p in products
    ]
    policy_texts = [f'{s["section"]}\n{s["title"]}\n{s["text"]}' for s in sections]
    vectors = embed(product_texts + policy_texts)
    np.savez_compressed(
        destination, model=MODEL, product_ids=[p["product_id"] for p in products],
        products=vectors[:len(products)], policies=vectors[len(products):],
        sections=json.dumps(sections, ensure_ascii=False),
    )


def search_products_semantically(
    query: str, top_k: int = 5, eligible_ids: set[int] | None = None,
    *, ranking: list[dict] | None = None,
) -> list[int]:
    with np.load(INDEX, allow_pickle=False) as index:
        if index["model"].item() != MODEL:
            raise ValueError("Reconstrua o índice para o modelo de embeddings atual.")
        ids = index["product_ids"]
        if eligible_ids is not None:
            mask = np.isin(ids, list(eligible_ids))
            ids, vectors = ids[mask], index["products"][mask]
        else:
            vectors = index["products"]
        if not len(ids):
            return []
        scores = vectors @ embed([query])[0]
        order = np.argsort(-scores, kind="stable")
        if ranking is not None:
            ranking.extend(
                {"product_id": int(ids[i]), "cosine_similarity": float(scores[i])}
                for i in order
            )
        return [int(ids[i]) for i in order[:top_k]]


def search_policies(
    query: str, top_k: int = 3, full_document: bool = False, *, audit: dict | None = None,
) -> list[dict]:
    source = "políticas_da_loja.pdf"
    if full_document:
        if audit is not None:
            audit["retrieval"] = "full_document"
        return [{"source": source, "text": POLICIES.read_text(encoding="utf-8")}]
    with np.load(INDEX, allow_pickle=False) as index:
        if index["model"].item() != MODEL:
            raise ValueError("Reconstrua o índice para o modelo de embeddings atual.")
        sections = json.loads(index["sections"].item())
        scores = index["policies"] @ embed([query])[0]
        order = np.argsort(-scores, kind="stable")
        matches = order[:top_k]
        # Sibling sections preserve rules that qualify tables and general statements.
        parents = {sections[i]["section"] for i in matches}
        if audit is not None:
            audit["embedding_ranking"] = [
                {"title": sections[i]["title"], "section": sections[i]["section"],
                 "cosine_similarity": float(scores[i]), "included": sections[i]["section"] in parents}
                for i in order
            ]
        return [{"source": source, **section} for section in sections if section["section"] in parents]
