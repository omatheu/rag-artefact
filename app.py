import json
import logging
import os

import streamlit as st

from src.agent.orchestrator import chat
from src.paths import DATABASE, INDEX, POLICIES


def show_audit(payload: str, turn: int) -> None:
    with st.expander("Auditoria da consulta (JSON)"):
        st.code(payload, language="json")
        st.download_button(
            "Baixar JSON", payload, file_name=f"auditoria-{turn}.json",
            mime="application/json", key=f"audit-download-{turn}",
        )


st.set_page_config(page_title="Empório da Música")
st.title("Empório da Música")

if not all(path.is_file() for path in (DATABASE, INDEX, POLICIES)):
    st.info("Prepare os dados com `python -m src.ingestion.pipeline` e recarregue a página.")
    st.stop()

if not os.getenv("GEMINI_API_KEY"):
    st.info("Configure GEMINI_API_KEY no ambiente e reinicie o aplicativo.")
    st.stop()

try:
    raw_id = os.getenv("DEMO_CUSTOMER_ID")
    customer_context = int(raw_id) if raw_id else None
    if customer_context is not None and customer_context <= 0:
        raise ValueError
except ValueError:
    st.error("DEMO_CUSTOMER_ID precisa ser um inteiro positivo.")
    st.stop()

if customer_context is not None:
    st.caption(f"Modo demonstração · Cliente simulado {customer_context}")
else:
    st.caption("Modo demonstração · Consultas de pedidos indisponíveis")

history = st.session_state.setdefault("history", [])
if st.button("Reiniciar conversa"):
    st.session_state.history = []
    st.rerun()

for index, entry in enumerate(history):
    with st.chat_message(entry["role"]):
        st.markdown(entry["content"])
        if "audit_json" in entry:
            show_audit(entry["audit_json"], index // 2 + 1)

if message := st.chat_input("Como podemos ajudar?", max_chars=2000):
    with st.chat_message("user"):
        st.markdown(message)
    with st.chat_message("assistant"), st.spinner("Consultando a loja…"):
        audit = []
        try:
            answer = chat(message, history, customer_context, audit=audit)
        except Exception as error:
            logging.getLogger(__name__).warning("Falha no atendimento (%s)", type(error).__name__)
            st.error("Não consegui consultar a loja agora. Tente novamente em instantes.")
            show_audit(json.dumps({"message": message, "tools": audit, "status": "error"},
                                  ensure_ascii=False, indent=2), len(history) // 2 + 1)
        else:
            payload = json.dumps({"message": message, "tools": audit, "answer": answer},
                                 ensure_ascii=False, indent=2)
            st.markdown(answer)
            show_audit(payload, len(history) // 2 + 1)
            history.extend([{"role": "user", "content": message},
                            {"role": "assistant", "content": answer, "audit_json": payload}])
