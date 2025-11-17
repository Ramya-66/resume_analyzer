import os
import io
import boto3
from pdfminer.high_level import extract_text as pdf_extract_text

def extract_text_with_textract(file_path, aws_config):
    """
    Uses AWS Textract synchronous AnalyzeDocument or DetectDocumentText (simple).
    This function expects AWS credentials are configured in aws_config or env.
    """
    # Minimal implementation: uses DetectDocumentText for PDFs/images (synchronous)
    session = boto3.Session(
        aws_access_key_id=aws_config.get("ACCESS_KEY") or None,
        aws_secret_access_key=aws_config.get("SECRET_KEY") or None,
        region_name=aws_config.get("REGION") or None
    )
    textract = session.client("textract")
    # Read file bytes
    with open(file_path, "rb") as f:
        b = f.read()
    # Call Textract
    response = textract.detect_document_text(Document={'Bytes': b})
    lines = []
    for item in response.get("Blocks", []):
        if item["BlockType"] == "LINE":
            lines.append(item["Text"])
    return "\n".join(lines)

def extract_text_textract_or_fallback(file_path, aws_config):
    use_textract = aws_config.get("USE_TEXTRACT", False)
    if use_textract and aws_config.get("ACCESS_KEY") and aws_config.get("SECRET_KEY"):
        try:
            text = extract_text_with_textract(file_path, aws_config)
            if text and text.strip():
                return text
        except Exception as e:
            print("Textract failed, falling back to pdfminer:", e)

    # Fallback: pdfminer for PDFs, plain read for txt
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        try:
            return pdf_extract_text(file_path)
        except Exception as e:
            print("pdfminer failed:", e)
            return ""
    else:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            print("fallback read failed:", e)
            return ""
