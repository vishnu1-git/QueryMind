import json
import httpx
from typing import Dict, Any, Optional
from app.services.llm.base import BaseLLMProvider
from app.config import settings

class AnthropicProvider(BaseLLMProvider):
    async def generate_sql(
        self,
        question: str,
        schema_context: str,
        dialect: str,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generates SQL query utilizing Anthropic Claude messages API."""
        if not settings.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not configured in settings.")

        model_name = model if model else "claude-3-5-sonnet-20240620"
        
        system_instruction = (
            "You are a database engineering expert.\n"
            f"Given a user's natural language question, write a syntactically correct SQL query in the '{dialect}' dialect.\n"
            "Use only tables and columns defined in the schema context below.\n"
            "Return strictly a JSON object with a single key 'sql' containing the SQL query.\n"
            "Format:\n"
            "{\n"
            '  "sql": "SELECT name FROM customers LIMIT 10;"\n'
            "}\n"
            "Do not return markdown tags or any conversational text around the JSON object."
        )

        user_content = (
            f"SCHEMA CONTEXT:\n{schema_context}\n\n"
            f"USER QUESTION: {question}\n\n"
            f"SQL DIALECT: {dialect}"
        )

        headers = {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        payload = {
            "model": model_name,
            "system": system_instruction,
            "messages": [
                {"role": "user", "content": user_content}
            ],
            "max_tokens": 1024,
            "temperature": 0.1
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                raise Exception(f"Anthropic API error ({response.status_code}): {response.text}")

            result = response.json()
            usage = result.get("usage", {})
            prompt_tokens = usage.get("input_tokens", 0)
            completion_tokens = usage.get("output_tokens", 0)

            content = result.get("content", [])
            if not content:
                raise Exception("Anthropic API returned empty content.")
                
            text = content[0].get("text", "")
            
            try:
                # Claude might sometimes prefix with text or block code. Strip block quotes if present.
                clean_text = text.strip()
                if clean_text.startswith("```json"):
                    clean_text = clean_text.split("```json")[1].split("```")[0].strip()
                elif clean_text.startswith("```"):
                    clean_text = clean_text.split("```")[1].split("```")[0].strip()
                    
                parsed_json = json.loads(clean_text)
                sql_query = parsed_json.get("sql", "")
            except json.JSONDecodeError as e:
                raise Exception(f"Failed to parse Claude SQL JSON output: {e}. Raw content: {text}")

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
        """Explains generated SQL query utilizing Anthropic Claude API."""
        if not settings.ANTHROPIC_API_KEY:
            return "Anthropic API key not configured. Cannot generate query explanation."

        model_name = model if model else "claude-3-5-sonnet-20240620"
        
        system_instruction = (
            "You are an expert technical communicator who translates technical database operations for business users.\n"
            "Explain what the provided SQL query does in clean, step-by-step plain English.\n"
            "Return the explanation formatted in clean markdown."
        )

        user_content = (
            f"ORIGINAL QUESTION: {question}\n\n"
            f"GENERATED SQL QUERY:\n```sql\n{sql_query}\n```"
        )

        headers = {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        payload = {
            "model": model_name,
            "system": system_instruction,
            "messages": [
                {"role": "user", "content": user_content}
            ],
            "max_tokens": 1024,
            "temperature": 0.2
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                raise Exception(f"Anthropic explanation error ({response.status_code}): {response.text}")

            result = response.json()
            content = result.get("content", [])
            if not content:
                return "Failed to parse explanation from Anthropic."
                
            explanation = content[0].get("text", "")
            return explanation.strip()
