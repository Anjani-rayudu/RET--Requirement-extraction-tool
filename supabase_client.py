"""Supabase client for database operations - FIXED for references_json column."""
import os
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from supabase import create_client, Client
from src.schemas import Requirement, ExtractedRequirement

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SupabaseClient:
    """Client for interacting with Supabase database."""
    
    def __init__(self, url: Optional[str] = None, key: Optional[str] = None):
        """
        Initialize Supabase client.
        
        Args:
            url: Supabase project URL (defaults to SUPABASE_URL env var)
            key: Supabase anon key (defaults to SUPABASE_KEY env var)
        """
        self.url = url or os.getenv('SUPABASE_URL')
        self.key = key or os.getenv('SUPABASE_KEY')
        
        if not self.url or not self.key:
            raise ValueError("Supabase URL and KEY must be provided or set in environment variables")
        
        self.client: Client = create_client(self.url, self.key)
        logger.info("Initialized Supabase client")
    
    def insert_requirement(self, requirement: Requirement) -> Optional[Dict[str, Any]]:
        """
        Insert a new requirement into the database.
        FIXED: Use references_json instead of references to match DB schema
        
        Args:
            requirement: Requirement object to insert
            
        Returns:
            Inserted requirement data or None on error
        """
        try:
            # FIXED: Map 'references' to 'references_json' for database
            data = {
                'source_doc': requirement.source_doc,
                'page': requirement.page,
                'raw_text': requirement.raw_text,
                'extracted_text': requirement.extracted_text,
                'is_complex': requirement.is_complex,
                'format_smart': requirement.format_smart,
                'format_ears': requirement.format_ears,
                'references_json': requirement.references,  # FIXED: changed from 'references'
                'metadata': requirement.metadata
            }
            
            # Only include ID if it exists
            if requirement.id:
                data['id'] = requirement.id
            
            response = self.client.table('requirements').insert(data).execute()
            
            if response.data and len(response.data) > 0:
                inserted_id = response.data[0].get('id', 'unknown')
                logger.info(f"Inserted requirement: {inserted_id}")
                return response.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Error inserting requirement: {e}")
            return None
    
    def insert_requirements_batch(self, requirements: List[Requirement]) -> int:
        """
        Insert multiple requirements in a batch.
        FIXED: Use references_json instead of references
        
        Args:
            requirements: List of Requirement objects
            
        Returns:
            Number of successfully inserted requirements
        """
        try:
            data = []
            for req in requirements:
                req_data = {
                    'source_doc': req.source_doc,
                    'page': req.page,
                    'raw_text': req.raw_text,
                    'extracted_text': req.extracted_text,
                    'is_complex': req.is_complex,
                    'format_smart': req.format_smart,
                    'format_ears': req.format_ears,
                    'references_json': req.references,  # FIXED: changed from 'references'
                    'metadata': req.metadata
                }
                
                if req.id:
                    req_data['id'] = req.id
                
                data.append(req_data)
            
            response = self.client.table('requirements').insert(data).execute()
            count = len(response.data) if response.data else 0
            logger.info(f"Inserted {count} requirements in batch")
            return count
            
        except Exception as e:
            logger.error(f"Error inserting requirements batch: {e}")
            return 0
    
    def get_requirement(self, requirement_id: str) -> Optional[Requirement]:
        """
        Get a requirement by ID.
        FIXED: Map references_json back to references for Python object
        
        Args:
            requirement_id: UUID of the requirement
            
        Returns:
            Requirement object or None if not found
        """
        try:
            response = self.client.table('requirements').select('*').eq('id', requirement_id).execute()
            
            if response.data and len(response.data) > 0:
                data = response.data[0]
                # FIXED: Map references_json back to references
                if 'references_json' in data:
                    data['references'] = data.pop('references_json')
                return Requirement(**data)
            return None
            
        except Exception as e:
            logger.error(f"Error getting requirement {requirement_id}: {e}")
            return None
    
    def get_requirements_by_document(self, source_doc: str) -> List[Requirement]:
        """
        Get all requirements from a specific document.
        FIXED: Map references_json back to references
        
        Args:
            source_doc: Source document filename
            
        Returns:
            List of Requirement objects
        """
        try:
            response = self.client.table('requirements').select('*').eq('source_doc', source_doc).order('page').execute()
            
            requirements = []
            if response.data:
                for data in response.data:
                    try:
                        # FIXED: Map references_json back to references
                        if 'references_json' in data:
                            data['references'] = data.pop('references_json')
                        req = Requirement(**data)
                        requirements.append(req)
                    except Exception as e:
                        logger.warning(f"Failed to parse requirement: {e}")
                        continue
            
            logger.info(f"Retrieved {len(requirements)} requirements from {source_doc}")
            return requirements
            
        except Exception as e:
            logger.error(f"Error getting requirements for document {source_doc}: {e}")
            return []
    
    def get_all_requirements(self) -> List[Requirement]:
        """
        Get all requirements from the database.
        FIXED: Map references_json back to references
        
        Returns:
            List of all Requirement objects
        """
        try:
            response = self.client.table('requirements').select('*').order('created_at', desc=True).execute()
            
            requirements = []
            if response.data:
                for data in response.data:
                    try:
                        # FIXED: Map references_json back to references
                        if 'references_json' in data:
                            data['references'] = data.pop('references_json')
                        req = Requirement(**data)
                        requirements.append(req)
                    except Exception as e:
                        logger.warning(f"Failed to parse requirement: {e}")
                        logger.warning(f"Data: {data}")
                        continue
            
            logger.info(f"Retrieved {len(requirements)} total requirements")
            return requirements
            
        except Exception as e:
            logger.error(f"Error getting all requirements: {e}")
            return []
    
    def update_requirement(self, requirement_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update a requirement.
        FIXED: Map references to references_json if present in updates
        
        Args:
            requirement_id: UUID of the requirement
            updates: Dictionary of fields to update
            
        Returns:
            Updated requirement data or None on error
        """
        try:
            # FIXED: If updating references, use references_json
            if 'references' in updates:
                updates['references_json'] = updates.pop('references')
            
            # Add updated_at timestamp
            updates['updated_at'] = datetime.utcnow().isoformat()
            
            response = self.client.table('requirements').update(updates).eq('id', requirement_id).execute()
            
            if response.data and len(response.data) > 0:
                logger.info(f"Updated requirement: {requirement_id}")
                return response.data[0]
            return None
            
        except Exception as e:
            logger.error(f"Error updating requirement {requirement_id}: {e}")
            return None
    
    def delete_requirement(self, requirement_id: str) -> bool:
        """
        Delete a requirement.
        
        Args:
            requirement_id: UUID of the requirement
            
        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            response = self.client.table('requirements').delete().eq('id', requirement_id).execute()
            logger.info(f"Deleted requirement: {requirement_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting requirement {requirement_id}: {e}")
            return False
    
    def get_document_list(self) -> List[str]:
        """
        Get list of all unique source documents.
        
        Returns:
            List of document filenames
        """
        try:
            response = self.client.table('requirements').select('source_doc').execute()
            
            documents = set()
            if response.data:
                for row in response.data:
                    documents.add(row['source_doc'])
            
            doc_list = sorted(list(documents))
            logger.info(f"Found {len(doc_list)} unique documents")
            return doc_list
            
        except Exception as e:
            logger.error(f"Error getting document list: {e}")
            return []
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get database statistics.
        
        Returns:
            Dictionary with statistics
        """
        try:
            response = self.client.table('requirements').select('*').execute()
            
            if not response.data:
                return {
                    'total_requirements': 0,
                    'total_documents': 0,
                    'complex_requirements': 0,
                    'smart_formatted': 0,
                    'ears_formatted': 0
                }
            
            total = len(response.data)
            complex_count = sum(1 for r in response.data if r.get('is_complex'))
            smart_count = sum(1 for r in response.data if r.get('format_smart'))
            ears_count = sum(1 for r in response.data if r.get('format_ears'))
            documents = set(r.get('source_doc') for r in response.data)
            
            stats = {
                'total_requirements': total,
                'total_documents': len(documents),
                'complex_requirements': complex_count,
                'smart_formatted': smart_count,
                'ears_formatted': ears_count
            }
            
            logger.info(f"Retrieved statistics: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
            return {
                'total_requirements': 0,
                'total_documents': 0,
                'complex_requirements': 0,
                'smart_formatted': 0,
                'ears_formatted': 0
            }