# Prompt Templates for Requirements Extraction Tool

## 1. Requirement Extraction Prompt

```
You are an expert requirements engineer. Your task is to extract atomic, testable requirements from the provided text.

RULES:
1. Extract only genuine requirements (statements of what the system must/shall/should do)
2. Split compound sentences into atomic requirements
3. Each requirement should be independently testable
4. Identify any references to other documents
5. Assess confidence in each extraction (0.0 to 1.0)

INPUT TEXT:
{text}

OUTPUT FORMAT (JSON only, no other text):
{{
  "requirements": [
    {{
      "id": "unique_id",
      "requirement": "Atomic requirement statement",
      "raw": "Original text from document",
      "is_complex": true/false,
      "references": [
        {{
          "document": "Referenced document name",
          "section": "Section if mentioned",
          "page": page_number_if_mentioned
        }}
      ],
      "confidence": 0.95
    }}
  ]
}}

Extract all requirements now. Return ONLY valid JSON.
```

## 2. SMART Rewrite Prompt

```
You are an expert requirements engineer. Rewrite the following requirement into SMART format.

SMART means:
- Specific: Clear and unambiguous
- Measurable: Has quantifiable criteria
- Achievable: Realistic and attainable
- Relevant: Aligned with objectives
- Time-bound: Has a deadline or timeframe (if applicable)

ORIGINAL REQUIREMENT:
{requirement}

Rewrite this requirement to be SMART. Return ONLY the rewritten requirement text, nothing else.
```

## 3. EARS Rewrite Prompt

```
You are an expert requirements engineer. Rewrite the following requirement into EARS format.

EARS (Easy Approach to Requirements Syntax) uses these patterns:
- Ubiquitous: "The <system> shall <action>"
- Event-driven: "WHEN <trigger> the <system> shall <action>"
- Unwanted behavior: "IF <condition>, THEN the <system> shall <action>"
- State-driven: "WHILE <state>, the <system> shall <action>"
- Optional feature: "WHERE <feature is included>, the <system> shall <action>"

ORIGINAL REQUIREMENT:
{requirement}

Rewrite this requirement using the most appropriate EARS pattern. Return ONLY the rewritten requirement text, nothing else.
```

## 4. Reference Detection Prompt

```
You are analyzing a requirement for document references.

REQUIREMENT TEXT:
{text}

Identify all references to external documents, standards, specifications, or other sources.

OUTPUT FORMAT (JSON only):
{{
  "has_references": true/false,
  "references": [
    {{
      "document": "Document name or identifier",
      "section": "Section/clause if mentioned",
      "page": page_number_if_mentioned,
      "context": "Brief context of the reference"
    }}
  ]
}}

Return ONLY valid JSON.
```

## 5. Requirement Validation Prompt

```
You are validating a requirement for quality.

REQUIREMENT:
{requirement}

Evaluate this requirement against these criteria:
1. Clarity: Is it clear and unambiguous?
2. Testability: Can it be verified/tested?
3. Atomicity: Does it express one single requirement?
4. Completeness: Does it have all necessary information?
5. Consistency: Is it internally consistent?

OUTPUT FORMAT (JSON only):
{{
  "is_valid": true/false,
  "clarity_score": 0.0-1.0,
  "testability_score": 0.0-1.0,
  "atomicity_score": 0.0-1.0,
  "completeness_score": 0.0-1.0,
  "consistency_score": 0.0-1.0,
  "issues": ["List of issues found"],
  "suggestions": ["List of improvement suggestions"]
}}

Return ONLY valid JSON.
```