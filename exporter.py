"""Export functionality for requirements."""
import pandas as pd
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from typing import List
import logging
from src.schemas import Requirement

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def export_to_csv(requirements: List[Requirement], filepath: str) -> bool:
    """
    Export requirements to CSV file.
    
    Args:
        requirements: List of Requirement objects
        filepath: Output file path
        
    Returns:
        True if successful, False otherwise
    """
    try:
        if not requirements:
            logger.warning("No requirements to export")
            return False
        
        # Convert to DataFrame
        data = []
        for req in requirements:
            row = {
                'ID': req.id,
                'Source Document': req.source_doc,
                'Page': req.page,
                'Raw Text': req.raw_text,
                'Extracted Text': req.extracted_text,
                'Is Complex': req.is_complex,
                'SMART Format': req.format_smart or '',
                'EARS Format': req.format_ears or '',
                'References': str(req.references) if req.references else '',
                'Created At': req.created_at.isoformat() if req.created_at else '',
                'Updated At': req.updated_at.isoformat() if req.updated_at else ''
            }
            data.append(row)
        
        df = pd.DataFrame(data)
        df.to_csv(filepath, index=False, encoding='utf-8')
        
        logger.info(f"Exported {len(requirements)} requirements to CSV: {filepath}")
        return True
        
    except Exception as e:
        logger.error(f"Error exporting to CSV: {e}")
        return False


def export_to_docx(requirements: List[Requirement], filepath: str) -> bool:
    """
    Export requirements to DOCX file.
    
    Args:
        requirements: List of Requirement objects
        filepath: Output file path
        
    Returns:
        True if successful, False otherwise
    """
    try:
        if not requirements:
            logger.warning("No requirements to export")
            return False
        
        doc = Document()
        
        # Add title
        title = doc.add_heading('Requirements Export', 0)
        title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        
        # Add metadata
        doc.add_paragraph(f"Total Requirements: {len(requirements)}")
        doc.add_paragraph(f"Export Date: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
        doc.add_paragraph()
        
        # Group by source document
        docs = {}
        for req in requirements:
            if req.source_doc not in docs:
                docs[req.source_doc] = []
            docs[req.source_doc].append(req)
        
        # Add requirements by document
        for doc_name, doc_reqs in docs.items():
            # Document header
            doc.add_heading(f"Source: {doc_name}", 1)
            doc.add_paragraph(f"Requirements: {len(doc_reqs)}")
            doc.add_paragraph()
            
            # Add each requirement
            for i, req in enumerate(doc_reqs, 1):
                # Requirement number
                req_heading = doc.add_heading(f"Requirement {i}", 2)
                
                # ID and Page
                p = doc.add_paragraph()
                p.add_run(f"ID: ").bold = True
                p.add_run(f"{req.id}\n")
                if req.page:
                    p.add_run(f"Page: ").bold = True
                    p.add_run(f"{req.page}\n")
                
                # Extracted Text
                p = doc.add_paragraph()
                p.add_run("Extracted Requirement:\n").bold = True
                p.add_run(req.extracted_text)
                
                # SMART Format
                if req.format_smart:
                    p = doc.add_paragraph()
                    run = p.add_run("SMART Format:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(0, 102, 204)
                    p.add_run(req.format_smart)
                
                # EARS Format
                if req.format_ears:
                    p = doc.add_paragraph()
                    run = p.add_run("EARS Format:\n")
                    run.bold = True
                    run.font.color.rgb = RGBColor(0, 153, 76)
                    p.add_run(req.format_ears)
                
                # Raw Text
                if req.raw_text and req.raw_text != req.extracted_text:
                    p = doc.add_paragraph()
                    p.add_run("Original Text:\n").italic = True
                    run = p.add_run(req.raw_text)
                    run.italic = True
                    run.font.size = Pt(9)
                
                # References
                if req.references:
                    p = doc.add_paragraph()
                    p.add_run("References:\n").bold = True
                    for ref in req.references:
                        ref_text = f"  • {ref.get('document', 'Unknown')}"
                        if ref.get('section'):
                            ref_text += f", Section {ref['section']}"
                        if ref.get('page'):
                            ref_text += f", Page {ref['page']}"
                        doc.add_paragraph(ref_text, style='List Bullet')
                
                # Separator
                doc.add_paragraph()
        
        # Save document
        doc.save(filepath)
        
        logger.info(f"Exported {len(requirements)} requirements to DOCX: {filepath}")
        return True
        
    except Exception as e:
        logger.error(f"Error exporting to DOCX: {e}")
        return False


def create_export_dataframe(requirements: List[Requirement]) -> pd.DataFrame:
    """
    Create a pandas DataFrame from requirements for display.
    
    Args:
        requirements: List of Requirement objects
        
    Returns:
        DataFrame with requirement data
    """
    data = []
    for req in requirements:
        row = {
            'ID': req.id[:8] + '...',  # Shortened ID for display
            'Source': req.source_doc,
            'Page': req.page or 'N/A',
            'Requirement': req.extracted_text[:100] + '...' if len(req.extracted_text) > 100 else req.extracted_text,
            'Complex': '✓' if req.is_complex else '',
            'SMART': '✓' if req.format_smart else '',
            'EARS': '✓' if req.format_ears else '',
            'References': len(req.references) if req.references else 0
        }
        data.append(row)
    
    return pd.DataFrame(data)