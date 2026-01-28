"""Data models and schemas for the Requirements Extraction Tool."""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class Reference(BaseModel):
    """Model for a document reference."""
    document: str
    section: Optional[str] = None
    page: Optional[int] = None


class ExtractedRequirement(BaseModel):
    """Model for an extracted requirement from ChatGPT."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    requirement: str
    raw: str
    is_complex: bool = False
    references: List[Reference] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    

class Requirement(BaseModel):
    """Complete requirement model for database storage."""
    # FIXED: Make id optional with default factory for new requirements
    # When loading from DB, id will be provided. When creating new ones, it auto-generates
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()))
    source_doc: str
    page: Optional[int] = None
    raw_text: str
    extracted_text: str
    is_complex: bool = False
    format_smart: Optional[str] = None
    format_ears: Optional[str] = None
    references: List[Dict[str, Any]] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


class ExtractionResult(BaseModel):
    """Result from requirement extraction process."""
    requirements: List[ExtractedRequirement]
    source_document: str
    total_extracted: int
    errors: List[str] = Field(default_factory=list)