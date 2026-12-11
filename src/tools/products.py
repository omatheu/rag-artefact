from src.retrieval.structured import active_promotions, find_products
from src.retrieval.semantic import search_products_semantically


def search_catalog(
    name: str | None = None, product_id: int | None = None, category: str | None = None,
    min_cents: int | None = None, max_cents: int | None = None, available_only: bool = False,
    promoted_only: bool = False, recommendation: str | None = None,
    *, audit: dict | None = None,
) -> dict:
    if min_cents is not None and max_cents is not None and min_cents > max_cents:
        raise ValueError("O preço mínimo deve ser menor ou igual ao máximo.")
    filters = {
        "name": name, "product_id": product_id, "category": category,
        "min_cents": min_cents, "max_cents": max_cents,
        "available_only": available_only or recommendation is not None,
        "promoted_only": promoted_only,
    }
    products = find_products(**filters)
    if audit is not None:
        audit["sql_filters"] = filters
        audit["sql_candidates"] = [product.copy() for product in products]
    if promoted_only:
        for product in products:
            product["active_promotions"] = active_promotions(product["product_id"])
    matched = len(products)
    if recommendation is not None:
        by_id = {product["product_id"]: product for product in products}
        ranking = [] if audit is not None else None
        ranked = search_products_semantically(recommendation, 5, set(by_id), ranking=ranking)
        if audit is not None and ranking is not None:
            audit["embedding_ranking"] = [
                {**item, "name": by_id[item["product_id"]]["name"]}
                for item in ranking
            ]
        products = [by_id[product_id] for product_id in ranked]
    return {"matched": matched, "products": products[:10]}
