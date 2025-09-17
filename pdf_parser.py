"""
PDF Parser for extracting text and information from booking PDFs.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover - optional dependency
    fitz = None

try:
    import pdfplumber
except ImportError:  # pragma: no cover - optional dependency
    pdfplumber = None

try:
    import PyPDF2
except ImportError:  # pragma: no cover - optional dependency
    PyPDF2 = None
import re

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PDFParser:
    """Extract text and structured data from booking PDFs."""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
    
    def extract_text_pymupdf(self) -> str:
        """Extract text using PyMuPDF (fitz)."""
        if fitz is None:
            logger.warning("PyMuPDF not installed; skipping fitz extraction")
            return ""

        try:
            doc = fitz.open(str(self.pdf_path))
            text = ""
            for page_num in range(doc.page_count):
                page = doc[page_num]
                text += page.get_text()
            doc.close()
            return text
        except Exception as e:
            logger.error(f"PyMuPDF extraction failed: {e}")
            return ""
    
    def extract_text_pdfplumber(self) -> str:
        """Extract text using pdfplumber."""
        if pdfplumber is None:
            logger.warning("pdfplumber not installed; skipping extraction")
            return ""

        try:
            text = ""
            with pdfplumber.open(str(self.pdf_path)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            return text
        except Exception as e:
            logger.error(f"pdfplumber extraction failed: {e}")
            return ""
    
    def extract_text_pypdf2(self) -> str:
        """Extract text using PyPDF2."""
        if PyPDF2 is None:
            logger.warning("PyPDF2 not installed; skipping extraction")
            return ""

        try:
            text = ""
            with open(self.pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text()
            return text
        except Exception as e:
            logger.error(f"PyPDF2 extraction failed: {e}")
            return ""
    
    def extract_text(self) -> str:
        """Extract text using multiple methods for robustness."""
        methods = [
            ("PyMuPDF", self.extract_text_pymupdf),
            ("pdfplumber", self.extract_text_pdfplumber),
            ("PyPDF2", self.extract_text_pypdf2)
        ]
        
        for method_name, method in methods:
            logger.info(f"Trying extraction with {method_name}")
            text = method()
            if text and len(text.strip()) > 50:  # Reasonable amount of text
                logger.info(f"Successfully extracted text with {method_name}")
                return text
        
        logger.warning("All extraction methods failed or returned insufficient text")
        return ""
    
    def extract_images(self) -> List[bytes]:
        """Extract images from PDF using PyMuPDF."""
        images = []
        try:
            doc = fitz.open(str(self.pdf_path))
            for page_num in range(doc.page_count):
                page = doc[page_num]
                image_list = page.get_images()
                
                for img_index, img in enumerate(image_list):
                    xref = img[0]
                    pix = fitz.Pixmap(doc, xref)
                    if pix.n < 5:  # GRAY or RGB
                        img_data = pix.tobytes("png")
                        images.append(img_data)
                    pix = None
            doc.close()
        except Exception as e:
            logger.error(f"Image extraction failed: {e}")
        
        return images
