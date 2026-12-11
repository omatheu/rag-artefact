from src.retrieval.structured import customer_orders


def get_orders(customer_id: int | None, order_id: int | None = None) -> dict:
    if customer_id is None:
        return {"status": "consulta exige contexto de cliente simulado configurado pela sessão"}
    return {"orders": customer_orders(customer_id, order_id)}
