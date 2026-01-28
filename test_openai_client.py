"""Tests for OpenAI client module."""
import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from src.openai_client import OpenAIClient
from src.schemas import ExtractedRequirement, ExtractionResult


@pytest.fixture
def mock_openai_client():
    """Create a mock OpenAI client."""
    with patch('openai_client.OpenAI') as mock:
        client = OpenAIClient(api_key='test_key')
        return client


class TestOpenAIClientInit:
    """Tests for OpenAI client initialization."""
    
    def test_init_with_api_key(self):
        """Test initialization with API key."""
        with patch('openai_client.OpenAI'):
            client = OpenAIClient(api_key='test_key')
            assert client.api_key == 'test_key'
    
    def test_init_without_api_key(self):
        """Test initialization without API key."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValueError, match="API key not provided"):
                OpenAIClient()
    
    def test_init_with_env_var(self):
        """Test initialization with environment variable."""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'env_key'}):
            with patch('openai_client.OpenAI'):
                client = OpenAIClient()
                assert client.api_key == 'env_key'
    
    def test_init_custom_model(self):
        """Test initialization with custom model."""
        with patch('openai_client.OpenAI'):
            client = OpenAIClient(api_key='test_key', model='gpt-4')
            assert client.model == 'gpt-4'


class TestJSONRepair:
    """Tests for JSON repair functionality."""
    
    def test_repair_json_with_markdown(self, mock_openai_client):
        """Test repairing JSON with markdown code blocks."""
        text = "```json\n{\"key\": \"value\"}\n```"
        repaired = mock_openai_client._repair_json(text)
        assert repaired == '{"key": "value"}'
    
    def test_repair_json_with_extra_text(self, mock_openai_client):
        """Test repairing JSON with extra text."""
        text = "Here is the JSON: {\"key\": \"value\"} and some more text"
        repaired = mock_openai_client._repair_json(text)
        assert repaired == '{"key": "value"}'
    
    def test_repair_json_already_clean(self, mock_openai_client):
        """Test repairing already clean JSON."""
        text = '{"key": "value"}'
        repaired = mock_openai_client._repair_json(text)
        assert repaired == '{"key": "value"}'


class TestExtractRequirements:
    """Tests for requirement extraction."""
    
    def test_extract_requirements_success(self, mock_openai_client):
        """Test successful requirement extraction."""
        # Mock response
        mock_response = {
            "requirements": [
                {
                    "id": "req-1",
                    "requirement": "The system shall authenticate users",
                    "raw": "Users must be authenticated",
                    "is_complex": False,
                    "references": [],
                    "confidence": 0.95
                }
            ]
        }
        
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content=json.dumps(mock_response)))]
            )
        )
        
        result = mock_openai_client.extract_requirements(
            "Users must be authenticated",
            "test.pdf"
        )
        
        assert isinstance(result, ExtractionResult)
        assert result.total_extracted == 1
        assert len(result.requirements) == 1
        assert result.requirements[0].requirement == "The system shall authenticate users"
    
    def test_extract_requirements_with_references(self, mock_openai_client):
        """Test extraction with document references."""
        mock_response = {
            "requirements": [
                {
                    "id": "req-1",
                    "requirement": "See ISO 9001 for quality standards",
                    "raw": "As per ISO 9001",
                    "is_complex": False,
                    "references": [
                        {
                            "document": "ISO 9001",
                            "section": None,
                            "page": None
                        }
                    ],
                    "confidence": 0.90
                }
            ]
        }
        
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content=json.dumps(mock_response)))]
            )
        )
        
        result = mock_openai_client.extract_requirements("As per ISO 9001", "test.pdf")
        
        assert len(result.requirements) == 1
        assert len(result.requirements[0].references) == 1
        assert result.requirements[0].references[0].document == "ISO 9001"
    
    def test_extract_requirements_json_error(self, mock_openai_client):
        """Test extraction with JSON parsing error."""
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content="Invalid JSON {"))]
            )
        )
        
        result = mock_openai_client.extract_requirements("test text", "test.pdf")
        
        assert result.total_extracted == 0
        assert len(result.errors) > 0
    
    def test_extract_requirements_api_error(self, mock_openai_client):
        """Test extraction with API error."""
        mock_openai_client.client.chat.completions.create = Mock(
            side_effect=Exception("API Error")
        )
        
        result = mock_openai_client.extract_requirements("test text", "test.pdf")
        
        assert result.total_extracted == 0
        assert len(result.errors) > 0


class TestRewriteRequirement:
    """Tests for requirement rewriting."""
    
    def test_rewrite_to_smart(self, mock_openai_client):
        """Test rewriting to SMART format."""
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content="Specific requirement text"))]
            )
        )
        
        result = mock_openai_client.rewrite_requirement(
            "Original requirement",
            "SMART"
        )
        
        assert result == "Specific requirement text"
    
    def test_rewrite_to_ears(self, mock_openai_client):
        """Test rewriting to EARS format."""
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content="The system shall perform action"))]
            )
        )
        
        result = mock_openai_client.rewrite_requirement(
            "Original requirement",
            "EARS"
        )
        
        assert "shall" in result
    
    def test_rewrite_to_original(self, mock_openai_client):
        """Test 'rewriting' to original (no-op)."""
        original = "Original requirement"
        result = mock_openai_client.rewrite_requirement(original, "ORIGINAL")
        
        assert result == original
    
    def test_rewrite_invalid_style(self, mock_openai_client):
        """Test rewriting with invalid style."""
        with pytest.raises(ValueError, match="Unknown style"):
            mock_openai_client.rewrite_requirement("test", "INVALID")
    
    def test_rewrite_case_insensitive(self, mock_openai_client):
        """Test that style parameter is case-insensitive."""
        result = mock_openai_client.rewrite_requirement("test", "original")
        assert result == "test"


class TestDetectReferences:
    """Tests for reference detection."""
    
    def test_detect_references_found(self, mock_openai_client):
        """Test detecting references successfully."""
        mock_response = {
            "has_references": True,
            "references": [
                {
                    "document": "ISO 9001",
                    "section": "5.3",
                    "page": None,
                    "context": "Quality standards"
                }
            ]
        }
        
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content=json.dumps(mock_response)))]
            )
        )
        
        result = mock_openai_client.detect_references("See ISO 9001 section 5.3")
        
        assert len(result) == 1
        assert result[0]["document"] == "ISO 9001"
    
    def test_detect_references_none(self, mock_openai_client):
        """Test when no references are found."""
        mock_response = {
            "has_references": False,
            "references": []
        }
        
        mock_openai_client.client.chat.completions.create = Mock(
            return_value=Mock(
                choices=[Mock(message=Mock(content=json.dumps(mock_response)))]
            )
        )
        
        result = mock_openai_client.detect_references("No references here")
        
        assert len(result) == 0
    
    def test_detect_references_error(self, mock_openai_client):
        """Test reference detection with error."""
        mock_openai_client.client.chat.completions.create = Mock(
            side_effect=Exception("API Error")
        )
        
        result = mock_openai_client.detect_references("test text")
        
        assert result == []