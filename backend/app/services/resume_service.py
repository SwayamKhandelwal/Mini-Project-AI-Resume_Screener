import re
import uuid
import hashlib
from pathlib import Path
from typing import Tuple, Optional, Dict, Any
import pymupdf  # PyMuPDF

from app.core.config import settings


class ResumeParserService:
    @staticmethod
    def validate_file(filename: str, content_type: Optional[str], file_bytes: bytes) -> Tuple[bool, Optional[str]]:
        """
        Validates file extension, reported content type, actual PDF magic bytes,
        and maximum allowed file size.
        """
        # 1. Check filename & extension
        if not filename:
            return False, "File must have a valid filename."
            
        ext = Path(filename).suffix.lower()
        if ext not in settings.ALLOWED_EXTENSIONS:
            return False, f"Invalid file extension '{ext}'. Only PDF documents (.pdf) are supported."

        # 2. Check content-type if provided
        if content_type and content_type.lower() not in settings.ALLOWED_CONTENT_TYPES:
            # Some browsers might send application/octet-stream; we will verify magic bytes regardless
            pass

        # 3. Check file size
        max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        if len(file_bytes) > max_bytes:
            return False, f"File exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB."

        if len(file_bytes) == 0:
            return False, "Uploaded file is empty (0 bytes)."

        # 4. Check PDF magic bytes (%PDF-)
        if not file_bytes.startswith(b"%PDF-"):
            return False, "File is not a valid PDF document (missing PDF magic header)."

        return True, None

    @staticmethod
    def extract_text_and_pages(file_bytes: bytes) -> Tuple[bool, str, Optional[str]]:
        """
        Extracts text from PDF bytes using PyMuPDF.
        Returns: (success, extracted_text, error_message)
        """
        try:
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        except Exception:
            return False, "", "Could not open file as a valid PDF document or file is corrupted."

        if doc.page_count == 0:
            doc.close()
            return False, "", "PDF contains no pages."

        full_text_list = []
        try:
            for page_index in range(doc.page_count):
                page = doc.load_page(page_index)
                page_text = page.get_text("text")
                if page_text:
                    full_text_list.append(page_text)
        except Exception:
            doc.close()
            return False, "", "Error extracting text from PDF pages."
        finally:
            doc.close()

        combined_text = "\n".join(full_text_list).strip()

        # Clean excess whitespaces
        cleaned_text = re.sub(r'\r\n|\r', '\n', combined_text)
        cleaned_text = re.sub(r'[ \t]+', ' ', cleaned_text)
        cleaned_text = re.sub(r'\n{3,}', '\n\n', cleaned_text).strip()

        # Check if text is extracted or if it's a scanned/image PDF without embedded text
        if not cleaned_text:
            return False, "", "No readable text found in PDF. Scanned PDFs / OCR are not supported in this phase."

        return True, cleaned_text, None

    @staticmethod
    def extract_basic_info(text: str) -> Dict[str, Optional[str]]:
        """
        Extracts candidate email and plausible name only when it can be identified reliably.
        """
        info: Dict[str, Optional[str]] = {
            "name": None,
            "email": None,
        }

        # 1. Extract email reliably with standard regex
        email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
        email_match = re.search(email_pattern, text)
        if email_match:
            info["email"] = email_match.group(0).lower().strip()

        # 2. Extract name with conservative heuristics:
        # Check first non-empty lines before contact details
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        for line in lines[:5]:
            # Skip if it contains email, phone digits, urls, or common headers
            if "@" in line or "http" in line or "resume" in line.lower() or "curriculum" in line.lower():
                continue
            if re.search(r'\d', line):
                continue
            # A typical name is 2 to 4 capitalized words, length 3 to 40 characters
            words = line.split()
            if 1 < len(words) <= 4:
                if all(w.isalpha() for w in words) and len(line) <= 40:
                    info["name"] = line.title()
                    break

        return info

    @staticmethod
    def save_file_safely(file_bytes: bytes, original_filename: str) -> str:
        """
        Generates a unique server-side filename (UUID + sha256 prefix) and saves to UPLOAD_DIR.
        Avoids path traversal and filename collision.
        Returns the absolute or relative server-side file path as string.
        """
        ext = Path(original_filename).suffix.lower()
        if ext != ".pdf":
            ext = ".pdf"

        # Unique server-side filename
        unique_id = uuid.uuid4().hex
        safe_name = f"resume_{unique_id}{ext}"
        
        target_path = settings.UPLOAD_DIR / safe_name
        target_path.write_bytes(file_bytes)
        
        return str(target_path)
