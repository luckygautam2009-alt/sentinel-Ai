import io
from fastapi import APIRouter, File, HTTPException, UploadFile
import pypdf

router = APIRouter()

MAX_DOC_CHARS = 8000


@router.post("/tasks/parse-doc")
async def parse_document(file: UploadFile = File(...)):
    """
    Parses uploaded .txt, .md, or .pdf files and returns extracted text.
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
            pdf_reader = pypdf.PdfReader(io.BytesIO(content_bytes))
            pages_text = []
            for page in pdf_reader.pages:
                text = page.extract_text()
                if text:
                    pages_text.append(text)
            extracted_text = "\n".join(pages_text)
        else:
            extracted_text = ""

        extracted_text = extracted_text.strip()
        if not extracted_text:
            raise HTTPException(
                status_code=400,
                detail="No readable text could be extracted from the document.",
            )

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
