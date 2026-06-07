import json
import httpx
from typing import Dict, Any, Optional
from app.services.llm.base import BaseLLMProvider
from app.config import settings

class GeminiProvider(BaseLLMProvider):
    async def generate_sql(
        self,
        question: str,
        schema_context: str,
        dialect: str,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generates SQL query utilizing Google Generative AI API (Gemini)."""
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not configured in settings.")

        model_name = model if model else "gemini-1.5-flash"
        
        system_instruction = (
            "You are a professional database engineering assistant.\n"
            f"Given a user's natural language question, write a syntactically correct SQL query in the '{dialect}' dialect.\n"
            "Use only tables and columns defined in the schema context below.\n"
            "Return strictly a JSON object with a single key 'sql' containing the SQL query.\n"
            "Format:\n"
            "{\n"
            '  "sql": "SELECT name FROM customers LIMIT 10;"\n'
            "}"
        )

        user_content = (
            f"SCHEMA CONTEXT:\n{schema_context}\n\n"
            f"USER QUESTION: {question}\n\n"
            f"SQL DIALECT: {dialect}"
        )

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={settings.GEMINI_API_KEY}"
        
        payload = {
          "contents": [
            {
              "parts": [
                {"text": user_content}
              ]
            }
          ],
          "systemInstruction": {
            "parts": [
              {"text": system_instruction}
            ]
          },
          "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json"
          }
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload)
            
            if response.status_code != 200:
                raise Exception(f"Gemini API error ({response.status_code}): {response.text}")

            result = response.json()
            
            # Extract token counts if available
            usage = result.get("usageMetadata", {})
            prompt_tokens = usage.get("promptTokenCount", 0)
            completion_tokens = usage.get("candidatesTokenCount", 0)

            candidates = result.get("candidates", [])
            if not candidates:
                raise Exception("Gemini API returned no response candidates.")
                
            content_parts = candidates[0].get("content", {}).get("parts", [])
            if not content_parts:
                raise Exception("Gemini candidate has no parts content.")
                
            text = content_parts[0].get("text", "")
            
            try:
                parsed_json = json.loads(text)
                sql_query = parsed_json.get("sql", "")
            except json.JSONDecodeError as e:
                raise Exception(f"Failed to parse Gemini SQL JSON output: {e}. Raw content: {text}")

            return {
                "sql": sql_query.strip(),
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens
            }

    async def explain_query(
        self,
        question: str,
        sql_query: str,
        model: Optional[str] = None
    ) -> str:
        """Explains generated SQL query utilizing Google Generative AI API (Gemini)."""
        if not settings.GEMINI_API_KEY:
            return "GEMINI_API_KEY not configured. Cannot generate query explanation."

        model_name = model if model else "gemini-1.5-flash"
        
        system_instruction = (
            "You are an expert technical communicator who translates technical database operations for business users.\n"
            "Explain what the provided SQL query does in clean, step-by-step plain English.\n"
            "Return the explanation formatted in clean markdown."
        )

        user_content = (
            f"ORIGINAL QUESTION: {question}\n\n"
            f"GENERATED SQL QUERY:\n```sql\n{sql_query}\n```"
        )

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={settings.GEMINI_API_KEY}"
        
        payload = {
          "contents": [
            {
              "parts": [
                {"text": user_content}
              ]
            }
          ],
          "systemInstruction": {
            "parts": [
              {"text": system_instruction}
            ]
          },
          "generationConfig": {
            "temperature": 0.2
          }
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload)
            
            if response.status_code != 200:
                raise Exception(f"Gemini explanation error ({response.status_code}): {response.text}")

            result = response.json()
            candidates = result.get("candidates", [])
            if not candidates:
                return "Failed to parse explanation from Gemini."
                
            content_parts = candidates[0].get("content", {}).get("parts", [])
            if not content_parts:
                return "Failed to retrieve Gemini explanation content."
                
            explanation = content_parts[0].get("text", "")
            return explanation.strip()
