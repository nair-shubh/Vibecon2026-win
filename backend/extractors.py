import io
import base64
import asyncio
from docx import Document
import fitz
from PIL import Image
from pillow_heif import register_heif_opener
from core import logger
from llm import claude

register_heif_opener()
MAX_VISION_PAGES = 6
TEXT_CAP = 40_000
TRANSCRIBE_PROMPT = ("Transcribe all text visible in these images exactly as written, top to bottom, keeping line breaks, "
                     "numbers, prices and symbols exactly. Do not summarize, explain or add anything. "
                     "If there is no readable text, reply with exactly NO_TEXT.")


class Unreadable(Exception):
    pass


def _jpeg_b64(img: Image.Image) -> str:
    img = img.convert("RGB")
    img.thumbnail((2000, 2000))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


async def transcribe(images_b64: list, session: str) -> str:
    text, _ = await claude("You transcribe documents exactly.", TRANSCRIBE_PROMPT, images=images_b64, max_tokens=6000)
    text = (text or "").strip()
    if not text or text == "NO_TEXT":
        raise Unreadable("no text in image")
    return text


def _txt(data: bytes) -> str:
    if b"\x00" in data[:4096]:
        raise Unreadable("binary data")
    text = data.decode("utf-8", errors="replace")
    if text.count("\ufffd") > max(5, len(text) // 50):
        raise Unreadable("not text")
    return text


def _docx(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)


def _pdf(data: bytes):
    """Returns (text, page_images_b64). Images are only rendered when the PDF has no real text layer."""
    doc = fitz.open(stream=data, filetype="pdf")
    text = "\n".join(page.get_text() for page in doc).strip()
    if len(text) >= 40 * min(len(doc), 3):
        return text, []
    images = []
    for page in list(doc)[:MAX_VISION_PAGES]:
        pix = page.get_pixmap(dpi=150)
        images.append(_jpeg_b64(Image.open(io.BytesIO(pix.tobytes("png")))))
    return text, images


async def extract_file(f: dict, data: bytes) -> tuple:
    """Returns (text, method) or raises Unreadable."""
    ext, session = f["extension"], f"study-{f['file_id']}"
    try:
        if ext == "txt":
            text, method = _txt(data), "txt"
        elif ext == "docx":
            text, method = await asyncio.to_thread(_docx, data), "docx"
        elif ext == "pdf":
            text, images = await asyncio.to_thread(_pdf, data)
            method = "pdf_text"
            if images:
                text, method = await transcribe(images, session), "pdf_vision"
        else:
            b64 = await asyncio.to_thread(lambda: _jpeg_b64(Image.open(io.BytesIO(data))))
            text, method = await transcribe([b64], session), "image_vision"
    except Unreadable:
        raise
    except Exception as e:
        logger.info(f"File {f['file_id']} unreadable: {type(e).__name__}: {e}")
        raise Unreadable(type(e).__name__)
    text = text.strip()
    if len(text) < 3:
        raise Unreadable("empty")
    return text[:TEXT_CAP], method
