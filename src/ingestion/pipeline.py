import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from src.ingestion.csv_loader import COLUMNS, csv_path, load_csvs
from src.ingestion.pdf_loader import SOURCE, extract_policies
from src.paths import DATABASE, INDEX, POLICIES, PROCESSED
from src.retrieval.semantic import build_index


def ingest() -> None:
    for source in [*(csv_path(table) for table in COLUMNS), SOURCE]:
        if not source.is_file():
            raise FileNotFoundError(source)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=PROCESSED) as directory:
        staging = Path(directory)
        print("CSV validados:", load_csvs(staging / DATABASE.name), flush=True)
        extract_policies(staging / POLICIES.name)
        print("Manual extraído com Docling.", flush=True)
        build_index(staging / DATABASE.name, staging / POLICIES.name, staging / INDEX.name)
        for target in (DATABASE, POLICIES, INDEX):
            (staging / target.name).replace(target)
        print(f"SQLite, Markdown e índice semântico disponíveis em {PROCESSED}", flush=True)


if __name__ == "__main__":
    try:
        ingest()
    except Exception as error:
        sys.exit(f"Falha na ingestão ({type(error).__name__}): {error}")
