import base64
import io
from pathlib import Path

from config import AZURE_OPENAI_DEPLOYMENT, get_openai_client


def extract_text_from_pdf(file_bytes: bytes) -> str:
    from PyPDF2 import PdfReader

    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n\n".join(pages)


def extract_text_from_docx(file_bytes: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(file_bytes))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)


def extract_text_from_pptx(file_bytes: bytes) -> str:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(file_bytes))
    slides = []
    for i, slide in enumerate(prs.slides, 1):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                texts.append(shape.text)
        if texts:
            slides.append(f"[Slide {i}]\n" + "\n".join(texts))
    return "\n\n".join(slides)


def extract_text_from_txt(file_bytes: bytes) -> str:
    return file_bytes.decode("utf-8", errors="replace")


def describe_image(file_bytes: bytes, filename: str) -> str:
    client = get_openai_client()
    ext = Path(filename).suffix.lower()
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
    }
    mime_type = mime_map.get(ext, "image/png")
    b64 = base64.b64encode(file_bytes).decode("utf-8")

    response = client.chat.completions.create(
        model=AZURE_OPENAI_DEPLOYMENT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Describe this image in detail for a customer meeting context. "
                            "If it's an architecture diagram, describe the components, connections, "
                            "and data flows. If it's a chart, describe the data and trends. "
                            "Be specific and factual."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                    },
                ],
            }
        ],
        max_tokens=1000,
    )
    return f"[Image: {filename}]\n{response.choices[0].message.content}"


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}


def load_document(file_bytes: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        return extract_text_from_pdf(file_bytes)
    elif ext == ".docx":
        return extract_text_from_docx(file_bytes)
    elif ext == ".pptx":
        return extract_text_from_pptx(file_bytes)
    elif ext in (".txt", ".md", ".csv"):
        return extract_text_from_txt(file_bytes)
    elif ext in IMAGE_EXTENSIONS:
        return describe_image(file_bytes, filename)
    else:
        return f"[Unsupported file type: {ext}]"


def load_all_documents(files: list[tuple[bytes, str]]) -> str:
    """Load multiple documents and combine into a single text block.

    Args:
        files: List of (file_bytes, filename) tuples.

    Returns:
        Combined text from all documents.
    """
    sections = []
    for file_bytes, filename in files:
        try:
            text = load_document(file_bytes, filename)
            sections.append(f"### Document: {filename}\n{text}")
        except Exception as e:
            sections.append(f"### Document: {filename}\n[Error reading file: {e}]")
    return "\n\n---\n\n".join(sections)
