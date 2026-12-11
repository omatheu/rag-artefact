import json
import logging
import os
from functools import partial
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.agent.prompts import SYSTEM_PROMPT
from src.tools.orders import get_orders
from src.tools.policies import get_policies
from src.tools.pricing import quote_product, shipping_quote
from src.tools.products import search_catalog

LOGGER = logging.getLogger(__name__)


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CatalogInput(ToolInput):
    name: str | None = Field(None, min_length=1, max_length=200)
    product_id: int | None = Field(None, gt=0)
    category: str | None = Field(None, min_length=1, max_length=100)
    min_cents: int | None = Field(None, ge=0)
    max_cents: int | None = Field(None, ge=0)
    available_only: bool = False
    promoted_only: bool = False
    recommendation: str | None = Field(None, min_length=1, max_length=1000)


class OrderInput(ToolInput):
    order_id: int | None = Field(None, gt=0)


class PolicyInput(ToolInput):
    query: str = Field(min_length=1, max_length=1000)
    full_document: bool = False


class PriceInput(ToolInput):
    product_id: int = Field(gt=0)
    payment_method: Literal["pix", "credit", "debit", "boleto"]


class ShippingInput(ToolInput):
    subtotal_cents: int = Field(ge=0, le=100_000_000)
    metropolitan: bool


TOOLS = {
    "search_catalog": (
        CatalogInput, search_catalog,
        "Busca instrumentos por nome parcial, ID, categoria exata ou faixa de preço de catálogo "
        "em centavos. Categorias são usadas no plural como no catálogo (ex.: Violões, Ukuleles). "
        "Use recommendation para recomendações e alternativas disponíveis com restrições do cliente. "
        "Use promoted_only para promoções ativas e available_only para opções de compra.",
    ),
    "get_orders": (
        OrderInput, None,
        "Consulta pedidos e itens da conta simulada da sessão. Envie order_id se informado; "
        "a ferramenta lista os pedidos recentes da própria conta quando o ID é omitido.",
    ),
    "get_policies": (
        PolicyInput, get_policies,
        "Busca seções do manual sobre horários, canais, pagamentos, trocas, garantias, "
        "frete, promoções e privacidade. Use full_document quando os trechos forem insuficientes.",
    ),
    "quote_product": (
        PriceInput, quote_product,
        "Calcula o preço do produto com promoção e forma de pagamento, incluindo parcelas "
        "sem juros no crédito. Use o ID confirmado pela busca do catálogo.",
    ),
    "shipping_quote": (
        ShippingInput, shipping_quote,
        "Calcula frete se souber o subtotal em centavos e se a entrega é na região "
        "metropolitana de Campo Grande. Para outras cidades, retorna a necessidade de cotação.",
    ),
}


def execute_tool(
    name: str, arguments: str, customer_context: int | None, *, audit: dict | None = None,
) -> str:
    if name not in TOOLS:
        return json.dumps({"erro": "Ferramenta indisponível."}, ensure_ascii=False)
    schema, function, _ = TOOLS[name]
    try:
        parameters = schema.model_validate_json(arguments)
        if name == "get_orders":
            function = partial(get_orders, customer_context)
        if audit is not None and name in {"search_catalog", "get_policies"}:
            function = partial(function, audit=audit)
        return json.dumps(function(**parameters.model_dump()), ensure_ascii=False)
    except (ValidationError, ValueError, OverflowError):
        return json.dumps({"erro": "Não foi possível concluir a consulta com os parâmetros fornecidos."},
                          ensure_ascii=False)
    except Exception as error:
        LOGGER.warning("Falha na ferramenta %s (%s)", name, type(error).__name__)
        return json.dumps({"erro": "Consulta indisponível no momento."}, ensure_ascii=False)


def chat(
    message: str, history: list[dict[str, str]], customer_context: int | None = None,
    *, client: OpenAI | None = None, audit: list[dict] | None = None,
) -> str:
    """Run one conversation turn with a trusted simulated customer ID, when configured."""
    if client is None:
        with OpenAI(
            api_key=os.environ["GEMINI_API_KEY"],
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            timeout=45, max_retries=1,
        ) as session:
            return chat(message, history, customer_context, client=session, audit=audit)

    limit = int(os.getenv("MAX_TOOL_CALLS", "10"))
    if not 1 <= limit <= 30:
        raise ValueError("MAX_TOOL_CALLS deve estar entre 1 e 30.")
    tools = [
        {"type": "function", "function": {
            "name": name, "parameters": schema.model_json_schema(), "description": description,
        }}
        for name, (schema, _, description) in TOOLS.items()
    ]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(
        {"role": item["role"], "content": item["content"]}
        for item in history[-20:] if item["role"] in {"user", "assistant"}
    )
    messages.append({"role": "user", "content": message})
    remaining = limit
    while True:
        response = client.chat.completions.create(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            messages=messages, tools=tools, tool_choice="auto" if remaining else "none",
        )
        if not response.choices:
            return "Não consegui concluir a consulta agora. Pode tentar de novo?"
        reply = response.choices[0].message
        calls = reply.tool_calls or []
        if not calls:
            return reply.content or "Não consegui concluir a consulta agora. Pode tentar de novo?"
        if remaining == 0:
            return "Não consegui concluir todas as consultas. Pode dividir a pergunta em partes?"
        # Preserve Gemini thought signatures attached to the tool calls.
        messages.append({
            "role": "assistant", "content": reply.content,
            "tool_calls": [call.model_dump(exclude_none=True) for call in calls],
        })
        for call in calls:
            event = None
            capture_payload = call.function.name in {
                "search_catalog", "get_policies", "quote_product", "shipping_quote"
            }
            if audit is not None:
                event = {"tool": call.function.name, "call_id": call.id}
                audit.append(event)
                if capture_payload:
                    try:
                        event["input"] = json.loads(call.function.arguments)
                    except ValueError:
                        event["input_error"] = "invalid_json"
            if remaining:
                output = execute_tool(call.function.name, call.function.arguments, customer_context, audit=event)
                remaining -= 1
            else:
                output = '{"erro":"Limite de consultas atingido."}'
            if event is not None and capture_payload:
                event["output"] = json.loads(output)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
