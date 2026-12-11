import re
from pathlib import Path

from src.paths import DATA

SOURCE = DATA / "políticas_da_loja.pdf"


def extract_policies(destination: Path) -> None:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    converter = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=PdfPipelineOptions(do_ocr=False)),
    })
    result = converter.convert(SOURCE)
    markdown = result.document.export_to_markdown()
    markdown = re.sub(r"^## (\d+\.\d+ )", r"### \1", markdown, flags=re.M)
    markdown = markdown.replace("## MANUAL DE POLÍTICAS E PROCEDIMENTOS",
                                "# MANUAL DE POLÍTICAS E PROCEDIMENTOS", 1)
    for heading in ("EMPÓRIO DA MÚSICA", "Sua música começa aqui.", "Atendimento ao Cliente"):
        markdown = markdown.replace(f"## {heading}\n", f"**{heading}**\n", 1)
    markdown = markdown.replace("reclamação).\n\n3. Consulta:", "reclamação).\n3. Consulta:")
    sections = re.findall(r"^## (\d+)\. ", markdown, flags=re.M)
    tables = re.findall(r"(?:^\|[^\n]*\|\n)+", markdown, flags=re.M)
    if sections != [str(number) for number in range(1, 11)] or [
        len(table.splitlines()) - 2 for table in tables
    ] != [7, 3, 4, 3]:
        raise ValueError("A extração produziu seções ou tabelas diferentes do manual conferido.")
    destination.write_text(markdown.rstrip() + "\n", encoding="utf-8")
