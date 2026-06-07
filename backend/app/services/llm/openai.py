import json
import httpx
from typing import Dict, Any, Optional
from app.services.llm.base import BaseLLMProvider
from app.config import settings

class OpenAIProvider(BaseLLMProvider):
    async def generate_sql(
        self,
        question: str,
        schema_context: str,
        dialect: str,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generates SQL query utilizing OpenAI Chat completions."""
        if not settings.OPENAI_API_KEY or settings.OPENAI_API_KEY == "sk-PASTE_YOUR_REAL_KEY_HERE":
            raise ValueError("OPENAI_API_KEY is not configured. Please supply a valid key in settings.")

        model_name = model if model else "gpt-4o-mini"
        
        system_instruction = (
            "You are a professional SQL database engineering assistant.\n"
            f"Given a user's natural language question, write a syntactically correct SQL query in the '{dialect}' dialect.\n"
            "Use only the tables and columns defined in the schema context below.\n"
            "Return strictly a JSON object with a single key 'sql' containing the SQL query.\n"
            "Example response format:\n"
            "{\n"
            '  "sql": "SELECT name FROM customers LIMIT 10;"\n'
            "}\n"
            "Do not return markdown syntax formatting, headers, or any conversational text around the JSON object."
        )

        user_content = (
            f"SCHEMA CONTEXT:\n{schema_context}\n\n"
            f"USER QUESTION: {question}\n\n"
            f"SQL DIALECT: {dialect}"
        )

        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_content}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                raise Exception(f"OpenAI API error ({response.status_code}): {response.text}")

            result = response.json()
            usage = result.get("usage", {})
            prompt_tokens = usage.get("prompt_tokens", 0)
            completion_tokens = usage.get("completion_tokens", 0)

            choices = result.get("choices", [])
            if not choices:
                raise Exception("OpenAI API response returned empty choices.")
                
            content = choices[0].get("message", {}).get("content", "")
            
            try:
                parsed_json = json.loads(content)
                sql_query = parsed_json.get("sql", "")
            except json.JSONDecodeError as e:
                raise Exception(f"Failed to parse OpenAI SQL JSON output: {e}. Output was: {content}")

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
        """Translates generated SQL queries into structured, plain-English explanations."""
        if not settings.OPENAI_API_KEY or settings.OPENAI_API_KEY == "sk-PASTE_YOUR_REAL_KEY_HERE":
            return "OpenAI API key not configured. Cannot generate plain English query explanation."

        model_name = model if model else "gpt-4o-mini"
        
        system_instruction = (
            "You are an expert technical communicator who translates technical database operations for business people.\n"
            "Describe what the provided SQL query does in clean, step-by-step plain English.\n"
            "Explain tables queried, joins made, filters applied, and what aggregate values are computed.\n"
            "Return the explanation formatted in clean markdown without mentioning SQL-specific terms like JOIN or WHERE if possible, preferring reader-friendly equivalents."
        )

        user_content = (
            f"ORIGINAL QUESTION: {question}\n\n"
            f"GENERATED SQL QUERY:\n```sql\n{sql_query}\n```"
        )

        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_content}
            ],
            "temperature": 0.2
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                raise Exception(f"OpenAI explanation error ({response.status_code}): {response.text}")

            result = response.json()
            choices = result.get("choices", [])
            if not choices:
                return "Failed to parse explanation from API."
                
            explanation = choices[0].get("message", {}).get("content", "")
            return explanation.strip()
