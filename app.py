import logging
import os

import streamlit as st

from src.agent.orchestrator import chat
from src.paths import DATABASE, INDEX, POLICIES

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

for entry in history:
    with st.chat_message(entry["role"]):
        st.markdown(entry["content"])

if message := st.chat_input("Como podemos ajudar?", max_chars=2000):
    with st.chat_message("user"):
        st.markdown(message)
    with st.chat_message("assistant"), st.spinner("Consultando a loja…"):
        try:
            answer = chat(message, history, customer_context)
        except Exception as error:
            logging.getLogger(__name__).warning("Falha no atendimento (%s)", type(error).__name__)
            st.error("Não consegui consultar a loja agora. Tente novamente em instantes.")
        else:
            st.markdown(answer)
            history.extend([{"role": "user", "content": message},
                            {"role": "assistant", "content": answer}])
