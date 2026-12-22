"""Optional OCR. Uses pytesseract only if BOTH the package and the Tesseract program are installed;
otherwise returns a clear 'not available' note instead of failing (the demo works without it)."""
from __future__ import annotations

import io
import shutil


def ocr_available() -> bool:
    try:
        import pytesseract  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


def extract_text(data: bytes, lang: str = "eng") -> dict:
    if not ocr_available():
        return {"available": False, "text": "",
                "note": "OCR not available (needs pytesseract, Pillow and the Tesseract program). Everything else still works."}
    import pytesseract
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            text = pytesseract.image_to_string(im.convert("L"), lang=lang)
    except Exception as exc:
        return {"available": True, "text": "", "note": f"OCR failed: {type(exc).__name__}"}
    return {"available": True, "text": " ".join(text.split()), "note": "ok"}
