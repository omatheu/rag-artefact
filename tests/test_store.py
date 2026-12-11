import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.agent.orchestrator import chat, execute_tool
from src.ingestion import csv_loader
from src.retrieval.semantic import search_policies, search_products_semantically
from src.retrieval.structured import find_products
from src.tools.orders import get_orders
from src.tools.pricing import installment_options, quote_product, shipping_quote
from src.tools.products import search_catalog
from src.paths import POLICIES


def test_csv_ingestion_is_repeatable_and_preserves_nulls(tmp_path):
    counts = {"categories": 9, "customers": 50, "products": 65,
              "orders": 20, "order_items": 22, "promotions": 25}
    for number in range(2):
        database = tmp_path / f"store-{number}.sqlite3"
        assert csv_loader.load_csvs(database) == counts
        with closing(sqlite3.connect(database)) as db:
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
            assert db.execute("SELECT COUNT(*) FROM orders WHERE tracking_code IS NULL").fetchone() == (12,)
            assert db.execute("SELECT COUNT(*) FROM products WHERE status != 'active'").fetchone() == (3,)


@pytest.mark.parametrize(
    ("column", "replacement"),
    [("category_id", "9999"), ("price_brl", "-1"), ("stock_quantity", "-1"),
     ("name", ""), ("product_id", "82")],
)
def test_csv_validation_rolls_back(tmp_path, monkeypatch, column, replacement):
    real_csv_path = csv_loader.csv_path
    with real_csv_path("products").open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        fieldnames = reader.fieldnames
        rows = list(reader)
    rows[0][column] = replacement
    path = tmp_path / "products.csv"
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    monkeypatch.setattr(csv_loader, "csv_path", lambda table: path if table == "products" else real_csv_path(table))
    database = tmp_path / "invalid.sqlite3"
    with pytest.raises(ValueError, match="products, registro"):
        csv_loader.load_csvs(database)
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT COUNT(*) FROM products").fetchone() == (0,)
        assert db.execute("SELECT COUNT(*) FROM categories").fetchone() == (0,)


def test_catalog_availability_and_budget():
    assert find_products(name="nome inexistente") == []
    assert find_products(name="' OR 1=1 --") == []
    assert find_products(name="giannini gf-3d")[0]["stock_quantity"] == 0
    assert not find_products(product_id=96, available_only=True)
    alternatives = search_catalog(category="violões", max_cents=90_000,
                                  recommendation="violão de cordas de aço")
    assert alternatives["products"]
    assert all(p["stock_quantity"] > 0 and p["price_cents"] <= 90_000 and p["status"] == "active"
               for p in alternatives["products"])
    assert search_products_semantically("ukulele", eligible_ids={121, 127})[0] in {121, 127}


def test_policy_extraction_and_matching():
    markdown = POLICIES.read_text(encoding="utf-8")
    assert markdown.count("\n## ") == 10
    assert markdown.count("\n|---") == 4
    assert "Parcela mínima de R$ 100,00" in markdown
    assert "O frete de devolução é por conta da loja" in markdown
    audit = {}
    matches = search_policies("comprei online e me arrependi, quanto tempo tenho para devolver?",
                              audit=audit)
    assert any("4.1 Direito de Arrependimento" in section["title"] for section in matches)
    assert {entry["title"] for entry in audit["embedding_ranking"] if entry["included"]} == {
        section["title"] for section in matches
    }
    assert search_policies("manual", full_document=True)[0]["text"] == markdown


def test_orders_access_and_missing_values():
    assert "status" in get_orders(None, 1)
    assert get_orders(3, 2)["orders"] == []
    order = get_orders(3, 1)["orders"][0]
    assert order["status"] == "delivered"
    assert order["estimated_delivery"] == "2025-10-25"
    assert order["items"] and order["items"][0]["quantity"] == 1
    assert not ({"email", "phone", "customer_id", "notes"} & order.keys())
    cancelled = get_orders(3, 19)["orders"][0]
    assert cancelled["tracking_code"] is None and cancelled["estimated_delivery"] is None


def test_pricing():
    pix = quote_product(121, "pix")
    assert pix["payable_cents"] == 43_920 and pix["discount_basis_points"] == 2000
    assert pix["pix_discount_applied"] is False
    assert quote_product(102, "pix")["discount_basis_points"] == 500
    credit = quote_product(121, "credit")
    assert credit["installments"][-1] == {
        "count": 5, "installment_cents": 8784, "installments_with_one_extra_cent": 0,
    }
    assert installment_options(120_000)[-1]["count"] == 12
    assert installment_options(119_999)[-1]["count"] == 11
    assert installment_options(4999) == []
    assert quote_product(96, "pix")["status"] == "produto indisponível"
    discontinued = next(p for p in find_products() if p["status"] == "discontinued")
    assert quote_product(discontinued["product_id"], "credit")["status"] == "produto indisponível"
    assert shipping_quote(49_999, True)["shipping_cents"] == 3500
    assert shipping_quote(50_000, True)["shipping_cents"] is None
    assert shipping_quote(50_001, True)["shipping_cents"] == 0
    assert shipping_quote(200_000, False)["shipping_cents"] is None


def test_tool_allowlist_and_input_validation():
    assert "erro" in json.loads(execute_tool("consultar_sql", '{"sql":"SELECT email FROM customers"}', 3))
    assert "erro" in json.loads(execute_tool("get_orders", '{"customer_id":1,"order_id":2}', 3))
    assert json.loads(execute_tool("get_orders", '{"order_id":2}', 3)) == {"orders": []}
    assert "erro" in json.loads(execute_tool("cancel_order", '{"order_id":1}', 3))
    assert "erro" in json.loads(execute_tool("shipping_quote", '{"subtotal_cents":100,"metropolitan":"false"}', 3))


def test_catalog_audit_contains_all_sql_candidates_and_embedding_scores():
    audit = {}
    arguments = json.dumps({
        "category": "Violões", "max_cents": 100_000, "recommendation": "violão de nylon para iniciante",
    })
    output = json.loads(execute_tool("search_catalog", arguments, None, audit=audit))
    candidates = audit["sql_candidates"]
    ranking = audit["embedding_ranking"]
    assert audit["sql_filters"]["available_only"] is True
    assert len(candidates) == len(ranking) == output["matched"] > len(output["products"])
    assert {item["product_id"] for item in candidates} == {item["product_id"] for item in ranking}
    scores = [item["cosine_similarity"] for item in ranking]
    assert scores == sorted(scores, reverse=True)
    assert [item["product_id"] for item in output["products"]] == [
        item["product_id"] for item in ranking[:5]
    ]
    assert "sql_candidates" not in output and "embedding_ranking" not in output


def test_chat_history_multiple_tools_and_limit(monkeypatch):
    monkeypatch.setenv("MAX_TOOL_CALLS", "2")
    from openai.types.chat import ChatCompletionMessage

    replies = iter([
        ChatCompletionMessage.model_validate({"role": "assistant", "tool_calls": [{
            "type": "function", "id": "one",
            "function": {"name": "get_orders", "arguments": '{"order_id":1}'},
            "extra_content": {"google": {"thought_signature": "test-signature"}},
        }]}),
        ChatCompletionMessage.model_validate({"role": "assistant", "tool_calls": [{
            "type": "function", "id": "two",
            "function": {"name": "quote_product", "arguments": '{"product_id":121,"payment_method":"pix"}'},
        }]}),
        ChatCompletionMessage(role="assistant", content="Resposta simulada."),
    ])
    requests = []

    def create(**kwargs):
        requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return SimpleNamespace(choices=[SimpleNamespace(message=next(replies))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    history = [{"role": "user", "content": "Meu orçamento é de R$ 900."}]
    audit = []
    assert chat("Pode consultar?", history, 3, client=client, audit=audit) == "Resposta simulada."
    assert audit[0] == {"tool": "get_orders", "call_id": "one"}
    assert audit[1]["output"]["payable_cents"] == 43_920
    assert requests[0]["messages"][1] == history[0]
    assert requests[1]["messages"][-2]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "test-signature"
    assert json.loads(requests[1]["messages"][-1]["content"])["orders"][0]["order_id"] == 1
    assert json.loads(requests[2]["messages"][-1]["content"])["payable_cents"] == 43_920
    assert requests[2]["tool_choice"] == "none"


def test_streamlit_session_and_reset(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-never-sent")
    monkeypatch.setenv("DEMO_CUSTOMER_ID", "3")
    calls = []

    def fake_chat(message, history, customer_context, *, audit):
        calls.append((message, list(history), customer_context))
        audit.append({"tool": "search_catalog", "sql_candidates": []})
        return "Resposta de teste."

    monkeypatch.setattr("src.agent.orchestrator.chat", fake_chat)
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py").run()
    assert not app.exception
    app.chat_input[0].set_value("Olá").run()
    assert json.loads(app.code[0].value)["tools"][0]["sql_candidates"] == []
    app.chat_input[0].set_value("E os pedidos?").run()
    assert calls[0] == ("Olá", [], 3)
    assert calls[1][1] == [
        {"role": "user", "content": "Olá"},
        {"role": "assistant", "content": "Resposta de teste.",
         "audit_json": app.code[0].value},
    ]
    assert len(app.chat_message) == 4
    app.button[0].click().run()
    assert not app.exception and len(app.chat_message) == 0
