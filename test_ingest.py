"""Tests for document ingestion module."""
import pytest
from pathlib import Path
import tempfile
from src.ingest import ingest_pdf, ingest_docx, ingest_document, IngestedDocument, DocumentPage


class TestDocumentPage:
    """Tests for DocumentPage class."""
    
    def test_document_page_creation(self):
        """Test creating a DocumentPage."""
        page = DocumentPage(
            page_number=1,
            text="Test content",
            metadata={'test': 'value'}
        )
        
        assert page.page_number == 1
        assert page.text == "Test content"
        assert page.metadata == {'test': 'value'}
    
    def test_document_page_repr(self):
        """Test DocumentPage string representation."""
        page = DocumentPage(1, "Test content")
        assert "DocumentPage" in repr(page)
        assert "page=1" in repr(page)


class TestIngestedDocument:
    """Tests for IngestedDocument class."""
    
    def test_ingested_document_creation(self):
        """Test creating an IngestedDocument."""
        pages = [
            DocumentPage(1, "Page 1 content"),
            DocumentPage(2, "Page 2 content")
        ]
        
        doc = IngestedDocument(
            filename="test.pdf",
            pages=pages,
            doc_type="pdf"
        )
        
        assert doc.filename == "test.pdf"
        assert doc.total_pages == 2
        assert doc.doc_type == "pdf"
    
    def test_get_full_text(self):
        """Test getting full document text."""
        pages = [
            DocumentPage(1, "Page 1"),
            DocumentPage(2, "Page 2")
        ]
        doc = IngestedDocument("test.pdf", pages, "pdf")
        
        full_text = doc.get_full_text()
        assert "Page 1" in full_text
        assert "Page 2" in full_text
    
    def test_get_page_text(self):
        """Test getting specific page text."""
        pages = [
            DocumentPage(1, "Page 1"),
            DocumentPage(2, "Page 2")
        ]
        doc = IngestedDocument("test.pdf", pages, "pdf")
        
        assert doc.get_page_text(1) == "Page 1"
        assert doc.get_page_text(2) == "Page 2"
        assert doc.get_page_text(3) is None


class TestPDFIngestion:
    """Tests for PDF ingestion."""
    
    def test_ingest_pdf_nonexistent_file(self):
        """Test ingesting a non-existent PDF file."""
        with pytest.raises(FileNotFoundError):
            ingest_pdf("nonexistent.pdf")
    
    def test_ingest_pdf_wrong_extension(self):
        """Test ingesting a file with wrong extension."""
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as tmp:
            tmp.write(b"test content")
            tmp_path = tmp.name
        
        try:
            with pytest.raises(ValueError, match="not a PDF"):
                ingest_pdf(tmp_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_ingest_pdf_invalid_file(self):
        """Test ingesting an invalid PDF file."""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b"not a real pdf")
            tmp_path = tmp.name
        
        try:
            with pytest.raises(ValueError):
                ingest_pdf(tmp_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


class TestDOCXIngestion:
    """Tests for DOCX ingestion."""
    
    def test_ingest_docx_nonexistent_file(self):
        """Test ingesting a non-existent DOCX file."""
        with pytest.raises(FileNotFoundError):
            ingest_docx("nonexistent.docx")
    
    def test_ingest_docx_wrong_extension(self):
        """Test ingesting a file with wrong extension."""
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as tmp:
            tmp.write(b"test content")
            tmp_path = tmp.name
        
        try:
            with pytest.raises(ValueError, match="not a DOCX"):
                ingest_docx(tmp_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_ingest_docx_invalid_file(self):
        """Test ingesting an invalid DOCX file."""
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as tmp:
            tmp.write(b"not a real docx")
            tmp_path = tmp.name
        
        try:
            with pytest.raises(ValueError):
                ingest_docx(tmp_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


class TestIngestDocument:
    """Tests for generic document ingestion."""
    
    def test_ingest_unsupported_type(self):
        """Test ingesting an unsupported file type."""
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as tmp:
            tmp.write(b"test content")
            tmp_path = tmp.name
        
        try:
            with pytest.raises(ValueError, match="Unsupported file type"):
                ingest_document(tmp_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)