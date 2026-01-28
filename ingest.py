"""Document ingestion module for PDF and DOCX files."""
import fitz  # PyMuPDF
from docx import Document
from typing import List, Dict, Optional
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DocumentPage:
    """Represents a single page or section of a document."""
    
    def __init__(self, page_number: int, text: str, metadata: Optional[Dict] = None):
        self.page_number = page_number
        self.text = text
        self.metadata = metadata or {}
    
    def __repr__(self):
        return f"DocumentPage(page={self.page_number}, chars={len(self.text)})"


class IngestedDocument:
    """Represents an ingested document with all its pages."""
    
    def __init__(self, filename: str, pages: List[DocumentPage], doc_type: str):
        self.filename = filename
        self.pages = pages
        self.doc_type = doc_type
        self.total_pages = len(pages)
    
    def get_full_text(self) -> str:
        """Get all text concatenated."""
        return "\n\n".join(page.text for page in self.pages)
    
    def get_page_text(self, page_number: int) -> Optional[str]:
        """Get text from a specific page."""
        for page in self.pages:
            if page.page_number == page_number:
                return page.text
        return None
    
    def __repr__(self):
        return f"IngestedDocument(filename={self.filename}, type={self.doc_type}, pages={self.total_pages})"


def ingest_pdf(file_path: str) -> IngestedDocument:
    """
    Ingest a PDF file and extract text page by page.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        IngestedDocument containing all pages
        
    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is not a valid PDF
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    if path.suffix.lower() != '.pdf':
        raise ValueError(f"File is not a PDF: {file_path}")
    
    try:
        logger.info(f"Opening PDF: {file_path}")
        doc = fitz.open(file_path)
        pages = []
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            
            # Clean up the text
            text = text.strip()
            
            if text:  # Only add pages with content
                doc_page = DocumentPage(
                    page_number=page_num + 1,
                    text=text,
                    metadata={
                        'width': page.rect.width,
                        'height': page.rect.height
                    }
                )
                pages.append(doc_page)
                logger.debug(f"Extracted page {page_num + 1}: {len(text)} characters")
        
        doc.close()
        logger.info(f"Successfully ingested PDF: {len(pages)} pages")
        
        return IngestedDocument(
            filename=path.name,
            pages=pages,
            doc_type='pdf'
        )
        
    except Exception as e:
        logger.error(f"Error ingesting PDF {file_path}: {str(e)}")
        raise ValueError(f"Failed to ingest PDF: {str(e)}")


def ingest_docx(file_path: str) -> IngestedDocument:
    """
    Ingest a DOCX file and extract text paragraph by paragraph.
    
    Args:
        file_path: Path to the DOCX file
        
    Returns:
        IngestedDocument containing all paragraphs as "pages"
        
    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is not a valid DOCX
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    if path.suffix.lower() != '.docx':
        raise ValueError(f"File is not a DOCX: {file_path}")
    
    try:
        logger.info(f"Opening DOCX: {file_path}")
        doc = Document(file_path)
        pages = []
        
        # Group paragraphs into logical sections (every 10 paragraphs = 1 "page")
        paragraphs_per_page = 10
        current_page_text = []
        page_number = 1
        
        for i, paragraph in enumerate(doc.paragraphs):
            text = paragraph.text.strip()
            
            if text:  # Only add non-empty paragraphs
                current_page_text.append(text)
            
            # Create a page every N paragraphs or at the end
            if len(current_page_text) >= paragraphs_per_page or i == len(doc.paragraphs) - 1:
                if current_page_text:
                    page_text = "\n\n".join(current_page_text)
                    doc_page = DocumentPage(
                        page_number=page_number,
                        text=page_text,
                        metadata={
                            'paragraph_count': len(current_page_text),
                            'paragraph_range': (i - len(current_page_text) + 1, i)
                        }
                    )
                    pages.append(doc_page)
                    logger.debug(f"Created section {page_number}: {len(current_page_text)} paragraphs")
                    
                    current_page_text = []
                    page_number += 1
        
        logger.info(f"Successfully ingested DOCX: {len(pages)} sections")
        
        return IngestedDocument(
            filename=path.name,
            pages=pages,
            doc_type='docx'
        )
        
    except Exception as e:
        logger.error(f"Error ingesting DOCX {file_path}: {str(e)}")
        raise ValueError(f"Failed to ingest DOCX: {str(e)}")


def ingest_document(file_path: str) -> IngestedDocument:
    """
    Ingest a document (PDF or DOCX) automatically detecting the type.
    
    Args:
        file_path: Path to the document file
        
    Returns:
        IngestedDocument
        
    Raises:
        ValueError: If file type is not supported
    """
    path = Path(file_path)
    suffix = path.suffix.lower()
    
    if suffix == '.pdf':
        return ingest_pdf(file_path)
    elif suffix == '.docx':
        return ingest_docx(file_path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}. Only .pdf and .docx are supported.")


def ingest_uploaded_file(uploaded_file) -> IngestedDocument:
    """
    Ingest a Streamlit uploaded file.
    
    Args:
        uploaded_file: Streamlit UploadedFile object
        
    Returns:
        IngestedDocument
    """
    import tempfile
    
    # Save uploaded file to temporary location
    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded_file.name).suffix) as tmp_file:
        tmp_file.write(uploaded_file.getvalue())
        tmp_path = tmp_file.name
    
    try:
        # Ingest the temporary file
        result = ingest_document(tmp_path)
        # Update filename to match uploaded file name
        result.filename = uploaded_file.name
        return result
    finally:
        # Clean up temporary file
        Path(tmp_path).unlink(missing_ok=True)