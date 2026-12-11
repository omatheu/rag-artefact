from src.retrieval.semantic import search_policies


def get_policies(
    query: str, full_document: bool = False, *, audit: dict | None = None,
) -> list[dict]:
    return search_policies(query, full_document=full_document, audit=audit)
