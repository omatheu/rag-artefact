# Empório da Música

[Português](README.md)

A Brazilian Portuguese customer support prototype for Artefact's AI Engineer challenge. The agent looks up instruments, prices, stock, promotions, orders, and store policies. It remembers customer preferences during the session and asks for more details when needed.

## Getting started

Use Python 3.12 and SQLite 3.37 or later. The six supplied CSVs and the store policy PDF are in `data/` with their original filenames. The loader expects names such as `desafio_tecnico_ai_eng - products.csv` and `políticas_da_loja.pdf`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.ingestion.pipeline
```

The first ingestion run downloads the Docling and Sentence Transformers models. The pipeline builds the SQLite database and search index locally. On machines without a GPU, you can install the CPU build of PyTorch first using its official package index at `https://download.pytorch.org/whl/cpu`.

Set the environment variables before starting Streamlit. The `.env.example` file lists the supported variables. To load a populated `.env` file in Bash, run `set -a`, `source .env`, and `set +a`.

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Gemini API key. Required to use the chat. |
| `GEMINI_MODEL` | Model with function calling support. Defaults to `gemini-3.5-flash-lite`. |
| `MAX_TOOL_CALLS` | Maximum tool calls per message, from 1 to 30. Defaults to 10. |
| `DEMO_CUSTOMER_ID` | Simulated customer ID set on the server. Order lookups are disabled when this variable is unset. Set it to `3` to look up sample order `1`. |

```bash
streamlit run app.py
python -m pytest -q
```

Run ingestion before running the tests. Similarity tests use the downloaded local model, and orchestrator tests mock the API.

## Architecture

![Agent workflow with orchestration, vector search, SQL queries, and Python functions](architecture.en.png)

1. The ingestion pipeline reads CSVs with pandas, normalizes data types, and loads SQLite with foreign keys and constraints. Docling converts the PDF's text layer to Markdown, and the pipeline validates the extracted structure. It then builds a search index for products and policy sections. The database, Markdown, and index are prepared in temporary files and placed in `data/processed/` once all stages succeed.
2. Retrieval uses parameterized queries and read-only SQLite connections. For recommendations, it filters the catalog by category, catalog price range, availability, and promotions before ranking candidates by semantic similarity. The pricing tool calculates the final promotional price.
3. The agent uses the OpenAI Python SDK with Gemini's compatible endpoint and validates tool arguments. The prompt defines the agent's persona and asks it to consult sources before making claims and to refer unresolved or ambiguous questions to staff. The order tool enforces ownership in code using the customer context set by the server.
4. Streamlit keeps conversation history in memory for the session. The orchestrator uses up to 20 previous messages to follow the conversation.

| Path | Responsibility |
|---|---|
| `src/ingestion/` | CSV loading and validation, PDF conversion, and artifact generation. |
| `src/retrieval/` | SQLite queries and local semantic similarity search. |
| `src/tools/` | Catalog, order, policy, pricing, and shipping operations. |
| `src/agent/` | Prompt, tool registration, conversation context, and Gemini API integration. |
| `app.py` | Chat interface and session history. |
| `tests/`, `evaluation/` | Automated tests and scenarios with manual evaluation criteria. |

### Design decisions and limitations

- SQLite is the source of truth for prices, product status, promotions, and stock. For the challenge's 65 products, normalized vectors in a NumPy file support similarity search without an external service. Multilingual MiniLM generates embeddings locally for Portuguese queries. The index contains catalog and policy content. Orders and personal information are excluded.
- The default model was selected for its function calling support and its latency and cost profile. The application sends the provider the tool results needed to answer. Authorized order details should be treated as account information during demonstrations.
- Calculations use cents, basis points, and explicit rounding. The installment rules in section 3.1 take precedence over the general table. When an amount cannot be divided evenly, some installments are one cent higher. If a product has multiple active promotions, the highest discount applies. The PIX discount cannot be combined with a promotion.
- The manual is ambiguous about the WhatsApp number and local shipping for orders totaling exactly R$500. The agent refers these cases to staff for confirmation. Shipping outside the local area requires an external quote.
- Authentication is simulated. The configured customer ID applies to all sessions on the instance, so order lookups should stay disabled on public deployments. The prototype provides order lookups only. A production deployment would need to authenticate each session and associate it with the correct customer on the server.
- Future work could validate more retrieval cases and tune ranking with real customer questions. Catalog text search accepts partial names, and semantic search supports recommendations. Promotions reflect the flags in the local data.

## Evaluation

The `evaluation/cases.json` file lists questions, sources, expected tools, and objective evaluation criteria. To evaluate the agent, open a new session for each scenario, compare the conversation with the expected facts, and record each turn's latency. Use the specified simulated customer for the order scenario. Live API conversations require a valid key. Automated tests exercise the integration with mocked responses.

## Use of coding assistants

Codex assisted with inspecting the source files, extracting the manual, implementing ingestion and the agent, and running tests. The evaluation criteria were based on the challenge data and store policies.
