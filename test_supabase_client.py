"""Tests for Supabase client module."""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from src.supabase_client import SupabaseClient
from src.schemas import Requirement


@pytest.fixture
def mock_supabase_client():
    """Create a mock Supabase client."""
    with patch('supabase_client.create_client') as mock_create:
        mock_client = Mock()
        mock_create.return_value = mock_client
        
        client = SupabaseClient(url='http://test.supabase.co', key='test_key')
        return client


@pytest.fixture
def sample_requirement():
    """Create a sample requirement for testing."""
    return Requirement(
        id='test-id-123',
        source_doc='test.pdf',
        page=1,
        raw_text='Original text',
        extracted_text='Extracted requirement',
        is_complex=False,
        references=[],
        metadata={'confidence': 0.95}
    )


class TestSupabaseClientInit:
    """Tests for Supabase client initialization."""
    
    def test_init_with_credentials(self):
        """Test initialization with URL and key."""
        with patch('supabase_client.create_client'):
            client = SupabaseClient(url='http://test.supabase.co', key='test_key')
            assert client.url == 'http://test.supabase.co'
            assert client.key == 'test_key'
    
    def test_init_without_credentials(self):
        """Test initialization without credentials."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValueError, match="URL and KEY must be provided"):
                SupabaseClient()
    
    def test_init_with_env_vars(self):
        """Test initialization with environment variables."""
        with patch.dict('os.environ', {
            'SUPABASE_URL': 'http://env.supabase.co',
            'SUPABASE_KEY': 'env_key'
        }):
            with patch('supabase_client.create_client'):
                client = SupabaseClient()
                assert client.url == 'http://env.supabase.co'
                assert client.key == 'env_key'


class TestInsertRequirement:
    """Tests for inserting requirements."""
    
    def test_insert_requirement_success(self, mock_supabase_client, sample_requirement):
        """Test successful requirement insertion."""
        mock_table = Mock()
        mock_table.insert.return_value.execute.return_value.data = [{'id': 'test-id-123'}]
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.insert_requirement(sample_requirement)
        
        assert result is not None
        assert result['id'] == 'test-id-123'
        mock_table.insert.assert_called_once()
    
    def test_insert_requirement_error(self, mock_supabase_client, sample_requirement):
        """Test requirement insertion with error."""
        mock_table = Mock()
        mock_table.insert.side_effect = Exception("Database error")
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.insert_requirement(sample_requirement)
        
        assert result is None


class TestInsertRequirementsBatch:
    """Tests for batch requirement insertion."""
    
    def test_insert_batch_success(self, mock_supabase_client):
        """Test successful batch insertion."""
        requirements = [
            Requirement(
                id=f'req-{i}',
                source_doc='test.pdf',
                page=i,
                raw_text=f'Raw {i}',
                extracted_text=f'Extracted {i}'
            )
            for i in range(5)
        ]
        
        mock_table = Mock()
        mock_table.insert.return_value.execute.return_value.data = [
            {'id': f'req-{i}'} for i in range(5)
        ]
        mock_supabase_client.client.table.return_value = mock_table
        
        count = mock_supabase_client.insert_requirements_batch(requirements)
        
        assert count == 5
        mock_table.insert.assert_called_once()
    
    def test_insert_batch_error(self, mock_supabase_client):
        """Test batch insertion with error."""
        requirements = [
            Requirement(
                id='req-1',
                source_doc='test.pdf',
                page=1,
                raw_text='Raw',
                extracted_text='Extracted'
            )
        ]
        
        mock_table = Mock()
        mock_table.insert.side_effect = Exception("Database error")
        mock_supabase_client.client.table.return_value = mock_table
        
        count = mock_supabase_client.insert_requirements_batch(requirements)
        
        assert count == 0


class TestGetRequirement:
    """Tests for retrieving a single requirement."""
    
    def test_get_requirement_found(self, mock_supabase_client):
        """Test getting an existing requirement."""
        mock_data = {
            'id': 'test-id',
            'source_doc': 'test.pdf',
            'page': 1,
            'raw_text': 'Raw',
            'extracted_text': 'Extracted',
            'is_complex': False,
            'format_smart': None,
            'format_ears': None,
            'references': [],
            'metadata': {},
            'created_at': None,
            'updated_at': None
        }
        
        mock_table = Mock()
        mock_table.select.return_value.eq.return_value.execute.return_value.data = [mock_data]
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.get_requirement('test-id')
        
        assert result is not None
        assert result.id == 'test-id'
    
    def test_get_requirement_not_found(self, mock_supabase_client):
        """Test getting a non-existent requirement."""
        mock_table = Mock()
        mock_table.select.return_value.eq.return_value.execute.return_value.data = []
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.get_requirement('nonexistent-id')
        
        assert result is None


class TestGetRequirementsByDocument:
    """Tests for retrieving requirements by document."""
    
    def test_get_requirements_by_document(self, mock_supabase_client):
        """Test getting requirements for a specific document."""
        mock_data = [
            {
                'id': f'req-{i}',
                'source_doc': 'test.pdf',
                'page': i,
                'raw_text': f'Raw {i}',
                'extracted_text': f'Extracted {i}',
                'is_complex': False,
                'format_smart': None,
                'format_ears': None,
                'references': [],
                'metadata': {},
                'created_at': None,
                'updated_at': None
            }
            for i in range(3)
        ]
        
        mock_table = Mock()
        mock_table.select.return_value.eq.return_value.order.return_value.execute.return_value.data = mock_data
        mock_supabase_client.client.table.return_value = mock_table
        
        results = mock_supabase_client.get_requirements_by_document('test.pdf')
        
        assert len(results) == 3
        assert all(req.source_doc == 'test.pdf' for req in results)


class TestUpdateRequirement:
    """Tests for updating requirements."""
    
    def test_update_requirement_success(self, mock_supabase_client):
        """Test successful requirement update."""
        mock_table = Mock()
        mock_table.update.return_value.eq.return_value.execute.return_value.data = [
            {'id': 'test-id', 'extracted_text': 'Updated text'}
        ]
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.update_requirement(
            'test-id',
            {'extracted_text': 'Updated text'}
        )
        
        assert result is not None
        assert result['extracted_text'] == 'Updated text'
    
    def test_update_requirement_adds_timestamp(self, mock_supabase_client):
        """Test that update adds updated_at timestamp."""
        mock_table = Mock()
        mock_table.update.return_value.eq.return_value.execute.return_value.data = [{}]
        mock_supabase_client.client.table.return_value = mock_table
        
        mock_supabase_client.update_requirement('test-id', {'field': 'value'})
        
        # Check that update was called with updated_at
        call_args = mock_table.update.call_args[0][0]
        assert 'updated_at' in call_args


class TestDeleteRequirement:
    """Tests for deleting requirements."""
    
    def test_delete_requirement_success(self, mock_supabase_client):
        """Test successful requirement deletion."""
        mock_table = Mock()
        mock_table.delete.return_value.eq.return_value.execute.return_value = Mock()
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.delete_requirement('test-id')
        
        assert result is True
    
    def test_delete_requirement_error(self, mock_supabase_client):
        """Test requirement deletion with error."""
        mock_table = Mock()
        mock_table.delete.side_effect = Exception("Database error")
        mock_supabase_client.client.table.return_value = mock_table
        
        result = mock_supabase_client.delete_requirement('test-id')
        
        assert result is False


class TestGetStatistics:
    """Tests for getting database statistics."""
    
    def test_get_statistics_with_data(self, mock_supabase_client):
        """Test getting statistics with data."""
        mock_data = [
            {'source_doc': 'doc1.pdf', 'is_complex': True, 'format_smart': 'text', 'format_ears': None},
            {'source_doc': 'doc1.pdf', 'is_complex': False, 'format_smart': None, 'format_ears': 'text'},
            {'source_doc': 'doc2.pdf', 'is_complex': False, 'format_smart': 'text', 'format_ears': 'text'},
        ]
        
        mock_table = Mock()
        mock_table.select.return_value.execute.return_value.data = mock_data
        mock_supabase_client.client.table.return_value = mock_table
        
        stats = mock_supabase_client.get_statistics()
        
        assert stats['total_requirements'] == 3
        assert stats['total_documents'] == 2
        assert stats['complex_requirements'] == 1
        assert stats['smart_formatted'] == 2
        assert stats['ears_formatted'] == 2
    
    def test_get_statistics_empty(self, mock_supabase_client):
        """Test getting statistics with no data."""
        mock_table = Mock()
        mock_table.select.return_value.execute.return_value.data = []
        mock_supabase_client.client.table.return_value = mock_table
        
        stats = mock_supabase_client.get_statistics()
        
        assert stats['total_requirements'] == 0
        assert stats['total_documents'] == 0