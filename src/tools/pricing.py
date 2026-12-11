from decimal import Decimal, ROUND_HALF_UP

from src.retrieval.structured import active_promotions, find_products


def discounted_cents(cents: int, basis_points: int) -> int:
    amount = Decimal(cents) * (10_000 - basis_points) / 10_000
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def installment_options(cents: int) -> list[dict]:
    # Section 3.1 specifies the minima by tier. Below R$ 50 the manual gives no rule.
    if cents < 5_000:
        return []
    options = []
    for count in range(1, 13):
        minimum = 0 if count <= 3 else 8_000 if count <= 6 else 10_000
        installment, remainder = divmod(cents, count)
        if installment >= minimum:
            options.append({
                "count": count,
                "installment_cents": installment,
                "installments_with_one_extra_cent": remainder,
            })
    return options


def quote_product(product_id: int, payment_method: str) -> dict:
    products = find_products(product_id=product_id)
    if not products:
        return {"status": "produto não encontrado"}
    product = products[0]
    if product["status"] != "active" or product["stock_quantity"] <= 0:
        return {"status": "produto indisponível", "product_id": product_id}

    price = product["price_cents"]
    promotions = active_promotions(product_id)
    promotion = promotions[0] if promotions else None
    discount = promotion["discount_basis_points"] if promotion else 500 if payment_method == "pix" else 0
    payable = discounted_cents(price, discount)
    quote = {
        "product_id": product_id, "name": product["name"], "payment_method": payment_method,
        "original_cents": price, "payable_cents": payable, "discount_basis_points": discount,
        "promotion": promotion["description"] if promotion else None,
        "pix_discount_applied": payment_method == "pix" and promotion is None,
    }
    if payment_method == "credit":
        quote["installments"] = installment_options(payable)
        if payable < 5_000:
            quote["notice"] = "Parcelamento abaixo de R$ 50 precisa de confirmação com a loja."
    return quote


def shipping_quote(subtotal_cents: int, metropolitan: bool) -> dict:
    if not metropolitan:
        return {"status": "cotação por CEP, peso e dimensões", "shipping_cents": None}
    if subtotal_cents == 50_000:
        return {"status": "frete para R$ 500 a confirmar com a loja", "shipping_cents": None}
    return {"shipping_cents": 0 if subtotal_cents > 50_000 else 3_500, "business_days": [1, 3]}
