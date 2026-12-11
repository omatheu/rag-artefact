FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/app/.cache/huggingface \
    HF_HUB_DISABLE_XET=1 \
    OMP_NUM_THREADS=4

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home app \
    && mkdir -p /app/data/processed "$HF_HOME" \
    && chown app:app /app/data/processed "$HF_HOME"

COPY app.py .
COPY src/ src/
COPY --chown=app:app data/ data/

USER app
EXPOSE 8501
CMD ["sh", "-ec", "if [ ! -f data/processed/store.sqlite3 ] || [ ! -f data/processed/policies.md ] || [ ! -f data/processed/search.npz ]; then python -m src.ingestion.pipeline; fi; exec streamlit run app.py --server.address=0.0.0.0 --server.headless=true --browser.gatherUsageStats=false"]
