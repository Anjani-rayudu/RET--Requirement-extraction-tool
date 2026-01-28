"""End-to-end integration tests."""
import pytest
from unittest.mock import Mock, patch, MagicMock
import tempfile
from pathlib import Path
from docx import Document

from src.ingest import ingest_docx
from src.openai_client import OpenAIClient
from src.supabase_client import SupabaseClient
from src.schemas import Requirement, ExtractedRequirement, ExtractionResult
from src.exporter import export_to_csv, export_to_docx


@pytest.fixture
def mock_openai_client():
    """Create a mock OpenAI client."""
    with patch('openai_client.OpenAI'):
        client = OpenAIClient(api_key='test_key')
        return client


@pytest.fixture
def mock_supabase_client():
    """Create a mock Supabase client."""
    with patch('supabase_client.create_client') as mock_create:
        mock_client = Mock()
        mock_create.return_value = mock_client
        
        client = SupabaseClient(url='http://test.supabase.co', key='test_key')
        return client


@pytest.fixture
def sample_docx():
    """Create a sample DOCX file for testing."""
    with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as tmp:
        doc = Document()
        doc.add_paragraph("The system shall authenticate users.")
        doc.add_paragraph("The system shall log all access attempts.")
        doc.add_paragraph("See ISO 9001 for quality standards.")
        doc.save(tmp.name)
        
        yield tmp.name
        
        Path(tmp.name).unlink(missing_ok=True)


class TestEndToEndWorkflow:
    """Test complete end-to-end workflow."""
    
    def test_full_extraction_workflow(self, sample_docx, mock_openai_client, mock_supabase_client):
        """Test full workflow: ingest -> extract -> save -> export."""
        
        # Step 1: Ingest document
        ingested_doc = ingest_docx(sample_docx)
        assert ingested_doc is not None
        assert ingested_doc.total_pages > 0
        
        # Step 2: Mock extraction
        mock_extraction_result = ExtractionResult(
            requirements=[
                ExtractedRequirement(
                    id='req-1',
                    requirement='The system shall authenticate users',
                    raw='The system shall authenticate users.',
                    is_complex=False,
                    references=[],
                    confidence=0.95
                ),
                ExtractedRequirement(
                    id='req-2',
                    requirement='The system shall log all access attempts',
                    raw='The system shall log all access attempts.',
                    is_complex=False,
                    references=[],
                    confidence=0.90
                )
            ],
            source_document=ingested_doc.filename,
            total_extracted=2
        )
        
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content='{"requirements": []}'))]
            )
        )
        
        with patch.object(mock_openai_client, 'extract_requirements', return_value=mock_extraction_result):
            result = mock_openai_client.extract_requirements(
                ingested_doc.get_full_text(),
                ingested_doc.filename
            )
        
        assert result.total_extracted == 2
        assert len(result.requirements) == 2
        
        # Step 3: Convert to Requirement objects
        requirements = []
        for extracted_req in result.requirements:
            req = Requirement(
                id=extracted_req.id,
                source_doc=ingested_doc.filename,
                page=1,
                raw_text=extracted_req.raw,
                extracted_text=extracted_req.requirement,
                is_complex=extracted_req.is_complex,
                references=[ref.dict() for ref in extracted_req.references],
                metadata={'confidence': extracted_req.confidence}
            )
            requirements.append(req)
        
        assert len(requirements) == 2
        
        # Step 4: Mock saving to database
        mock_table = Mock()
        mock_table.insert.return_value.execute.return_value.data = [{'id': req.id} for req in requirements]
        mock_supabase_client.client.table.return_value = mock_table
        
        saved_count = mock_supabase_client.insert_requirements_batch(requirements)
        assert saved_count == 2
        
        # Step 5: Export to CSV
        with tempfile.NamedTemporaryFile(suffix='.csv', delete=False) as csv_tmp:
            csv_path = csv_tmp.name
        
        try:
            success = export_to_csv(requirements, csv_path)
            assert success is True
            assert Path(csv_path).exists()
            
            # Verify CSV content
            with open(csv_path, 'r') as f:
                content = f.read()
                assert 'authenticate' in content
                assert 'log all access' in content
        finally:
            Path(csv_path).unlink(missing_ok=True)
        
        # Step 6: Export to DOCX
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as docx_tmp:
            docx_path = docx_tmp.name
        
        try:
            success = export_to_docx(requirements, docx_path)
            assert success is True
            assert Path(docx_path).exists()
        finally:
            Path(docx_path).unlink(missing_ok=True)
    
    def test_rewrite_workflow(self, mock_openai_client, mock_supabase_client):
        """Test requirement rewriting workflow."""
        
        # Create a requirement
        req = Requirement(
            id='req-1',
            source_doc='test.pdf',
            page=1,
            raw_text='Users must be authenticated',
            extracted_text='The system shall authenticate users'
        )
        
        # Mock rewrite to SMART
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(
                    content='The system shall authenticate all users within 2 seconds using OAuth 2.0 by end of Q1 2024'
                ))]
            )
        )
        
        smart_text = mock_openai_client.rewrite_requirement(req.extracted_text, 'SMART')
        assert 'authenticate' in smart_text
        
        # Mock saving the rewrite
        mock_table = Mock()
        mock_table.update.return_value.eq.return_value.execute.return_value.data = [
            {'id': req.id, 'format_smart': smart_text}
        ]
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.update_requirement(req.id, {'format_smart': smart_text})
        assert result is not None
    
    def test_reference_detection_workflow(self, mock_openai_client):
        """Test workflow for detecting and handling references."""
        
        text = "The system shall comply with ISO 9001 section 5.3 requirements"
        
        # Mock reference detection
        import json
        mock_response = {
            "has_references": True,
            "references": [
                {
                    "document": "ISO 9001",
                    "section": "5.3",
                    "page": None,
                    "context": "Quality requirements"
                }
            ]
        }
        
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content=json.dumps(mock_response)))]
            )
        )
        
        references = mock_openai_client.detect_references(text)
        
        assert len(references) > 0
        assert references[0]['document'] == 'ISO 9001'
        assert references[0]['section'] == '5.3'
    
    def test_error_handling_workflow(self, sample_docx, mock_openai_client, mock_supabase_client):
        """Test error handling in the workflow."""
        
        # Ingest document successfully
        ingested_doc = ingest_docx(sample_docx)
        assert ingested_doc is not None
        
        # Mock extraction failure
        mock_openai_client.client.chat.completions.create = Mock(
            side_effect=Exception("API Error")
        )
        
        result = mock_openai_client.extract_requirements(
            ingested_doc.get_full_text(),
            ingested_doc.filename
        )
        
        # Should handle error gracefully
        assert result.total_extracted == 0
        assert len(result.errors) > 0
        
        # Test database error handling
        mock_table = Mock()
        mock_table.insert.side_effect = Exception("Database error")
        mock_supabase_client.client.table.return_value = mock_table
        
        req = Requirement(
            id='req-1',
            source_doc='test.pdf',
            page=1,
            raw_text='test',
            extracted_text='test'
        )
        
        result = mock_supabase_client.insert_requirement(req)
        assert result is None


class TestDataConsistency:
    """Test data consistency across operations."""
    
    def test_requirement_roundtrip(self, mock_supabase_client):
        """Test that requirement data remains consistent through save/load cycle."""
        
        original_req = Requirement(
            id='test-id',
            source_doc='test.pdf',
            page=5,
            raw_text='Original raw text',
            extracted_text='Extracted requirement text',
            is_complex=True,
            format_smart='SMART formatted text',
            format_ears='EARS formatted text',
            references=[{'document': 'ISO 9001', 'section': '5.3'}],
            metadata={'confidence': 0.95}
        )
        
        # Mock insert
        mock_table = Mock()
        mock_table.insert.return_value.execute.return_value.data = [original_req.dict()]
        mock_supabase_client.client.table.return_value = mock_table
        
        inserted = mock_supabase_client.insert_requirement(original_req)
        assert inserted is not None
        
        # Mock retrieve
        mock_table.select.return_value.eq.return_value.execute.return_value.data = [original_req.dict()]
        
        retrieved = mock_supabase_client.get_requirement(original_req.id)
        
        # Verify all fields match
        assert retrieved.id == original_req.id
        assert retrieved.source_doc == original_req.source_doc
        assert retrieved.page == original_req.page
        assert retrieved.extracted_text == original_req.extracted_text
        assert retrieved.is_complex == original_req.is_complex
        assert retrieved.format_smart == original_req.format_smart
        assert retrieved.format_ears == original_req.format_ears