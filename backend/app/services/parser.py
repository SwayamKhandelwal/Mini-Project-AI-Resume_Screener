import io
import re
from pathlib import Path
from pypdf import PdfReader
import docx

class DocumentParser:
    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        text = ""
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        except Exception as e:
            text = f"Error reading PDF: {str(e)}"
        return text.strip()

    @staticmethod
    def extract_text_from_docx(file_bytes: bytes) -> str:
        text = ""
        try:
            doc = docx.Document(io.BytesIO(file_bytes))
            for para in doc.paragraphs:
                if para.text:
                    text += para.text + "\n"
            for table in doc.tables:
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_data:
                        text += " | ".join(row_data) + "\n"
        except Exception as e:
            text = f"Error reading DOCX: {str(e)}"
        return text.strip()

    @classmethod
    def parse_file(cls, filename: str, content: bytes) -> str:
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            raw_text = cls.extract_text_from_pdf(content)
        elif ext in [".docx", ".doc"]:
            raw_text = cls.extract_text_from_docx(content)
        else:
            try:
                raw_text = content.decode("utf-8", errors="ignore")
            except Exception:
                raw_text = ""
        
        # Clean multiple newlines and carriage returns
        cleaned_text = re.sub(r'\r\n|\r', '\n', raw_text)
        cleaned_text = re.sub(r'\n{3,}', '\n\n', cleaned_text)
        return cleaned_text.strip()
