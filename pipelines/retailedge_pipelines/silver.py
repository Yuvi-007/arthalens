"""Silver layer: Docling conversion, cached by the PDF's SHA-256 so re-runs skip the slow step."""

import hashlib
from pathlib import Path

from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import DoclingDocument

ROOT = Path(__file__).resolve().parents[2]
SILVER_DIR = ROOT / "data" / "silver"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _converter() -> DocumentConverter:
    # Seed PDFs all have text layers, so OCR stays off; tables still go through the model.
    options = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=True,
        accelerator_options=AcceleratorOptions(device=AcceleratorDevice.AUTO),
    )
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


def load_or_convert(pdf: Path, cache_dir: Path = SILVER_DIR) -> DoclingDocument:
    cache = cache_dir / f"{sha256_file(pdf)}.docling.json"
    if cache.exists():
        return DoclingDocument.load_from_json(cache)
    document = _converter().convert(pdf).document
    cache_dir.mkdir(parents=True, exist_ok=True)
    partial = cache.with_suffix(".partial")
    document.save_as_json(partial)
    partial.replace(cache)
    return document


if __name__ == "__main__":
    import sys
    import time

    for name in sys.argv[1:]:
        started = time.monotonic()
        doc = load_or_convert(Path(name))
        print(
            f"{Path(name).name}: {len(doc.pages)} pages, {time.monotonic() - started:.0f}s",
            flush=True,
        )
