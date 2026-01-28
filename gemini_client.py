"""
Google Gemini v1 API client for requirement extraction and rewriting.
"""

import os
import json
import logging
from typing import List, Dict, Optional

import google.generativeai as genai
from tenacity import retry, stop_after_attempt, wait_exponential
from src.schemas import ExtractedRequirement, ExtractionResult
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GeminiClient:
    """
    Google Gemini v1 API client using the new `generate_content()` signature.
    """

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")

        if not self.api_key:
            raise ValueError("Gemini API key is missing! Set GEMINI_API_KEY in .env")

        self.model_name = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash-lite")

        # Configure Gemini API
        genai.configure(api_key=self.api_key)

        # New API requires explicit model_name=
        self.model = genai.GenerativeModel(model_name=self.model_name)

        logger.info(f"Initialized Gemini client with model: {self.model_name}")

    # -----------------------------------------------------
    # JSON Repair Helper
    # -----------------------------------------------------
    def _repair_json(self, text: str) -> str:
        text = text.strip()

        # Remove markdown fences
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]

        if text.endswith("```"):
            text = text[:-3]

        text = text.strip()

        # Extract JSON block
        start = text.find("{")
        end = text.rfind("}")

        if start != -1 and end != -1:
            return text[start:end + 1]

        return text

    # -----------------------------------------------------
    # Extract text from response (NEVER use response.text)
    # -----------------------------------------------------
    def _extract_text_from_response(self, response) -> str:
        """
        Safely extract text from Gemini response without using response.text
        This avoids the "not simple text" error completely.
        """
        text_parts = []
        
        try:
            # Access candidates directly
            for candidate in response.candidates:
                for part in candidate.content.parts:
                    if hasattr(part, 'text') and part.text:
                        text_parts.append(part.text)
            
            if not text_parts:
                logger.warning("No text parts found in response")
                return ""
                
            return ''.join(text_parts)
            
        except Exception as e:
            logger.error(f"Error extracting text from response: {e}")
            # Last resort: try to convert response to string
            return str(response)

    # -----------------------------------------------------
    # Core Gemini Call (v1 API) - BULLETPROOF VERSION
    # -----------------------------------------------------
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=6))
    def _call_gemini(self, prompt: str, temperature: float = 0.3) -> str:
        try:
            response = self.model.generate_content(
                contents=prompt,
                generation_config={
                    "temperature": temperature,
                    "max_output_tokens": 4096,  # Increased to avoid truncation
                }
            )

            # NEVER use response.text - always extract from parts
            return self._extract_text_from_response(response)

        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise

    # -----------------------------------------------------
    # Requirement Extraction
    # -----------------------------------------------------
    def extract_requirements(self, text: str, source_document: str = "unknown") -> ExtractionResult:
        logger.info(f"Extracting requirements from text ({len(text)} chars)")

        prompt = f"""
You are an expert requirements engineer. Extract atomic, testable requirements.

INPUT TEXT:
{text}

Return ONLY valid JSON in the following structure. DO NOT add any explanations before or after the JSON. Ensure all strings are properly escaped and the JSON is valid:

{{
  "requirements": [
    {{
      "id": "unique_id",
      "requirement": "Atomic requirement statement",
      "raw": "Original text segment",
      "is_complex": false,
      "references": [],
      "confidence": 0.95
    }}
  ]
}}

IMPORTANT: Make sure all JSON strings are complete and properly terminated. Do not truncate any strings.
"""

        try:
            raw_response = self._call_gemini(prompt)
            
            if not raw_response or not raw_response.strip():
                logger.error("Empty response from Gemini")
                return ExtractionResult(
                    requirements=[],
                    source_document=source_document,
                    total_extracted=0,
                    errors=["Empty response from API"]
                )
            
            cleaned = self._repair_json(raw_response)

            try:
                parsed = json.loads(cleaned)
            except Exception as e:
                logger.error(f"JSON parse error: {e}\nResponse was:\n{cleaned[:500]}...")
                
                # Try to salvage partial results
                try:
                    # Attempt to fix common JSON issues
                    fixed = cleaned
                    # Add closing brackets if missing
                    open_braces = fixed.count('{')
                    close_braces = fixed.count('}')
                    if open_braces > close_braces:
                        fixed += '}' * (open_braces - close_braces)
                    
                    open_brackets = fixed.count('[')
                    close_brackets = fixed.count(']')
                    if open_brackets > close_brackets:
                        fixed += ']' * (open_brackets - close_brackets)
                    
                    parsed = json.loads(fixed)
                    logger.info("Successfully repaired JSON")
                except:
                    return ExtractionResult(
                        requirements=[],
                        source_document=source_document,
                        total_extracted=0,
                        errors=[f"JSON parse error: {str(e)}"]
                    )

            requirements = []
            for entry in parsed.get("requirements", []):
                try:
                    req = ExtractedRequirement(**entry)
                    requirements.append(req)
                except Exception as e:
                    logger.warning(f"Requirement parsing failed: {e}")

            return ExtractionResult(
                requirements=requirements,
                source_document=source_document,
                total_extracted=len(requirements)
            )

        except Exception as e:
            logger.error(f"Extraction failure: {e}")
            return ExtractionResult(
                requirements=[],
                source_document=source_document,
                total_extracted=0,
                errors=[str(e)]
            )

    # -----------------------------------------------------
    # Requirement Rewriting: SMART / EARS
    # -----------------------------------------------------
    def rewrite_requirement(self, requirement: str, style: str) -> str:
        style = style.upper()

        if style == "ORIGINAL":
            return requirement

        if style == "SMART":
            prompt = f"""
Rewrite the following requirement using the SMART format.
Return ONLY the rewritten SMART requirement.

Requirement:
{requirement}
"""

        elif style == "EARS":
            prompt = f"""
Rewrite the following requirement using the correct EARS syntax.
Return ONLY the rewritten EARS-style requirement.

Requirement:
{requirement}
"""

        else:
            raise ValueError(f"Invalid rewriting style: {style}")

        return self._call_gemini(prompt, temperature=0.5).strip()

    # -----------------------------------------------------
    # Reference Detection
    # -----------------------------------------------------
    def detect_references(self, text: str) -> List[Dict]:
        prompt = f"""
Identify references to external documents found in the text below.

TEXT:
{text}

Return ONLY JSON:
{{
  "references": [
    {{
      "document": "name of external document",
      "section": "section if available",
      "page": null,
      "context": "excerpt of mention"
    }}
  ]
}}
"""

        try:
            raw = self._call_gemini(prompt)
            cleaned = self._repair_json(raw)
            parsed = json.loads(cleaned)
            return parsed.get("references", [])
        except Exception as e:
            logger.error(f"Reference detection error: {e}")
            return []