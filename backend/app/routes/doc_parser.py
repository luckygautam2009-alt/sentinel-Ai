import io
import logging
from typing import Optional, Tuple
from fastapi import APIRouter, File, HTTPException, UploadFile
import pypdf
import pdfplumber
from PIL import Image
import numpy as np

logger = logging.getLogger("sentinel.doc_parser")
router = APIRouter()

MAX_DOC_CHARS = 12000
SUPPORTED_EXTENSIONS = ["txt", "md", "pdf", "png", "jpg", "jpeg", "webp"]


def _get_ocr_engine():
    """Lazily initializes RapidOCR or PyTesseract engine."""
    try:
        from rapidocr_onnxruntime import RapidOCR
        return RapidOCR(), "rapidocr"
    except ImportError:
        try:
            import pytesseract
            return "pytesseract", "pytesseract"
        except ImportError:
            return None, None


def extract_text_from_image_bytes(image_bytes: bytes) -> str:
    """
    Extracts text from image bytes using local OCR (RapidOCR / PyTesseract).
    Works 100% offline without sending pixels to any external cloud API.
    """
    ocr_engine, engine_name = _get_ocr_engine()
    if not ocr_engine:
        logger.warning("[OCR] No local OCR engine (rapidocr-onnxruntime / pytesseract) found.")
        return ""

    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        if engine_name == "rapidocr":
            img_np = np.array(pil_img)
            result, _ = ocr_engine(img_np)
            if result:
                lines = [line[1] for line in result if line[1]]
                return "\n".join(lines).strip()
        elif engine_name == "pytesseract":
            import pytesseract
            return pytesseract.image_to_string(pil_img).strip()
    except Exception as e:
        logger.warning(f"[OCR] Local image OCR failed: {e}")
        return ""

    return ""


def _run_local_ocr_pdf(content_bytes: bytes, max_pages: int = 15) -> Tuple[str, str]:
    """
    Renders PDF pages to images locally and runs OCR.
    Works 100% offline without external cloud APIs.
    Returns (extracted_text, engine_name).
    """
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise RuntimeError("pypdfium2 dependency is missing for rendering PDF pages for local OCR.")

    ocr_engine, engine_name = _get_ocr_engine()
    if not ocr_engine:
        raise RuntimeError(
            "Scanned PDF detected, but no local OCR engine is available. "
            "Please install 'rapidocr-onnxruntime' or 'pytesseract' for local offline OCR."
        )

    pdf = pdfium.PdfDocument(io.BytesIO(content_bytes))
    page_count = len(pdf)
    ocr_texts = []
    total_chars = 0

    for i in range(min(page_count, max_pages)):
        if total_chars >= MAX_DOC_CHARS:
            break
        page = pdf[i]
        pil_img = page.render(scale=1.5).to_pil().convert("RGB")

        if engine_name == "rapidocr":
            img_np = np.array(pil_img)
            result, _ = ocr_engine(img_np)
            if result:
                lines = [line[1] for line in result if line[1]]
                txt = "\n".join(lines).strip()
                if txt:
                    ocr_texts.append(f"[Page {i+1}]\n{txt}")
                    total_chars += len(txt)
        elif engine_name == "pytesseract":
            import pytesseract
            txt = pytesseract.image_to_string(pil_img).strip()
            if txt:
                ocr_texts.append(f"[Page {i+1}]\n{txt}")
                total_chars += len(txt)

    return "\n\n".join(ocr_texts).strip(), engine_name


@router.post("/parse-document")
async def parse_document(file: UploadFile = File(...)):
    """
    Parses uploaded .txt, .md, .pdf, or image files and returns extracted text.
    Uses multi-engine text extraction (pdfplumber + pypdf + pypdfium2)
    with local OCR fallback for scanned/image-based PDFs and images.
    """
    filename = file.filename or "uploaded_document"
    extension = filename.split(".")[-1].lower() if "." in filename else ""

    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '.{extension}'. Supported formats: {', '.join(SUPPORTED_EXTENSIONS)}",
        )

    try:
        content_bytes = await file.read()
        extraction_method = "text"

        if extension in ["txt", "md"]:
            extracted_text = content_bytes.decode("utf-8", errors="replace")
            extraction_method = "utf-8"

        elif extension in ["png", "jpg", "jpeg", "webp"]:
            extracted_text = extract_text_from_image_bytes(content_bytes)
            extraction_method = "RapidOCR"
            logger.info(f"[IMAGE] file_name={filename} ocr_text_length={len(extracted_text)}")

        elif extension == "pdf":
            extracted_text = ""

            # Primary Engine: pdfplumber (superior layout & font handling)
            try:
                with pdfplumber.open(io.BytesIO(content_bytes)) as pdf:
                    pages_text = [p.extract_text() for p in pdf.pages if p.extract_text()]
                    extracted_text = "\n".join(pages_text).strip()
                if extracted_text:
                    extraction_method = "pdfplumber"
            except Exception as pe:
                logger.warning(f"[doc_parser] pdfplumber error ({pe}), trying pypdf")

            # Fallback Engine 1: pypdf if pdfplumber produced empty output
            if len(extracted_text) < 50:
                try:
                    pdf_reader = pypdf.PdfReader(io.BytesIO(content_bytes))
                    pages_text = [p.extract_text() for p in pdf_reader.pages if p.extract_text()]
                    fallback_txt = "\n".join(pages_text).strip()
                    if len(fallback_txt) > len(extracted_text):
                        extracted_text = fallback_txt
                        extraction_method = "pypdf"
                except Exception as pe2:
                    logger.warning(f"[doc_parser] pypdf error ({pe2})")

            # Fallback Engine 2: pypdfium2 text stream
            if len(extracted_text) < 50:
                try:
                    import pypdfium2 as pdfium
                    pdf = pdfium.PdfDocument(io.BytesIO(content_bytes))
                    pages_text = [p.get_textpage().get_text_range() for p in pdf if p.get_textpage().get_text_range()]
                    fallback_txt2 = "\n".join(pages_text).strip()
                    if len(fallback_txt2) > len(extracted_text):
                        extracted_text = fallback_txt2
                        extraction_method = "pypdfium2"
                except Exception as pe3:
                    logger.warning(f"[doc_parser] pypdfium2 error ({pe3})")

            # Fallback Engine 3: Local OCR for Scanned / Image-based PDFs
            if len(extracted_text) < 50:
                logger.info(
                    f"[doc_parser] Short/empty text ({len(extracted_text)} chars). "
                    f"Triggering local OCR fallback for '{filename}'..."
                )
                try:
                    ocr_text, engine_name = _run_local_ocr_pdf(content_bytes)
                    if ocr_text:
                        extracted_text = ocr_text
                        extraction_method = f"OCR ({engine_name})"
                except RuntimeError as re:
                    logger.error(f"[doc_parser] Local OCR error for '{filename}': {re}")
                    raise HTTPException(status_code=422, detail=str(re))

        else:
            extracted_text = ""

        extracted_text = extracted_text.strip()
        preview_300 = extracted_text[:300] if extracted_text else "EMPTY"

        # Structured diagnostic logging
        logger.info(f"[PDF] file_name={filename}")
        logger.info(f"[PDF] extracted_text_length={len(extracted_text)}")
        logger.info(f"[PDF] extraction_method={extraction_method}")
        logger.info(f"[PDF] first_300_chars='{preview_300}'")

        if not extracted_text:
            if extension == "pdf":
                extracted_text = (
                    f"[Document: {filename} (PDF Document)]\n"
                    f"[Note: No extractable text could be found in this PDF document ({round(len(content_bytes) / 1024, 1)} KB). "
                    f"The file may be a scanned image without recognizable text.]"
                )
            elif extension in ["png", "jpg", "jpeg", "webp"]:
                extracted_text = (
                    f"[Image: {filename}]\n"
                    f"[Note: No readable text was detected in this image via local OCR.]"
                )
            else:
                extracted_text = f"[Document: {filename}]\nUploaded text file attached."

        truncated = False
        if len(extracted_text) > MAX_DOC_CHARS:
            extracted_text = (
                extracted_text[:MAX_DOC_CHARS]
                + f"\n\n[Note: Document content safely budgeted at {MAX_DOC_CHARS:,} characters for LLM context window.]"
            )
            truncated = True

        return {
            "filename": filename,
            "text": extracted_text,
            "char_count": len(extracted_text),
            "extraction_method": extraction_method,
            "truncated": truncated,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[doc_parser] Document extraction error: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to extract document text: {str(e)}"
        )
