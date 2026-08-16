import io
import logging
from fastapi import APIRouter, File, HTTPException, UploadFile
import pypdf
import pdfplumber

logger = logging.getLogger("sentinel.doc_parser")
router = APIRouter()

MAX_DOC_CHARS = 8000


@router.post("/parse-document")
async def parse_document(file: UploadFile = File(...)):
    """
    Parses uploaded .txt, .md, or .pdf files and returns extracted text.
    Uses dual PDF extraction engines (pdfplumber + pypdf) for maximum reliability.
    Text is capped at 8,000 characters to protect context window limits.
    """
    filename = file.filename or "uploaded_document"
    extension = filename.split(".")[-1].lower() if "." in filename else ""

    if extension not in ["txt", "md", "pdf"]:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '.{extension}'. Supported formats are .txt, .md, and .pdf",
        )

    try:
        content_bytes = await file.read()

        if extension in ["txt", "md"]:
            extracted_text = content_bytes.decode("utf-8", errors="replace")
        elif extension == "pdf":
            extracted_text = ""
            # Primary Engine: pdfplumber (superior handling of fonts/layout streams)
            try:
                with pdfplumber.open(io.BytesIO(content_bytes)) as pdf:
                    pages_text = []
                    for page in pdf.pages:
                        t = page.extract_text()
                        if t:
                            pages_text.append(t)
                    extracted_text = "\n".join(pages_text)
            except Exception as pe:
                logger.warning(f"[doc_parser] pdfplumber engine error ({pe}), attempting pypdf fallback")

            # Fallback Engine: pypdf if pdfplumber produced empty output
            if not extracted_text.strip():
                try:
                    pdf_reader = pypdf.PdfReader(io.BytesIO(content_bytes))
                    pages_text = []
                    for page in pdf_reader.pages:
                        text = page.extract_text()
                        if text:
                            pages_text.append(text)
                    extracted_text = "\n".join(pages_text)
                except Exception as pe2:
                    logger.warning(f"[doc_parser] pypdf fallback error ({pe2})")
        else:
            extracted_text = ""

        extracted_text = extracted_text.strip()

        snippet = extracted_text[:100] if extracted_text else "EMPTY"
        logger.info(
            f"[doc_parser] File received: filename='{filename}', ext='{extension}', "
            f"bytes_read={len(content_bytes)}, extracted_len={len(extracted_text)}, "
            f"snippet='{snippet}'"
        )

        if not extracted_text:
            if extension == "pdf":
                detail_msg = (
                    "Document parse error: No readable text could be extracted. This PDF appears to be "
                    "scanned/image-based with no selectable text layer. Try a text-based PDF or a .txt/.md file."
                )
            else:
                detail_msg = "Document parse error: No readable text could be extracted from the document."

            raise HTTPException(status_code=400, detail=detail_msg)

        truncated = False
        if len(extracted_text) > MAX_DOC_CHARS:
            extracted_text = (
                extracted_text[:MAX_DOC_CHARS]
                + "\n\n[Note: Document content truncated at 8,000 characters]"
            )
            truncated = True

        return {
            "filename": filename,
            "text": extracted_text,
            "char_count": len(extracted_text),
            "truncated": truncated,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to extract document text: {str(e)}"
        )
