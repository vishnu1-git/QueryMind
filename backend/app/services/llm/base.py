from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class BaseLLMProvider(ABC):
    @abstractmethod
    async def generate_sql(
        self,
        question: str,
        schema_context: str,
        dialect: str,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generates SQL query for a question and database schema context.

        Args:
            question: The natural language request.
            schema_context: Detailed descriptions of tables and columns retrieved by RAG.
            dialect: SQL dialect (e.g. 'sqlite', 'postgresql', 'mysql').
            model: Model name parameter.

        Returns:
            Dict containing:
              - "sql": str
              - "prompt_tokens": int
              - "completion_tokens": int
        """
        pass

    @abstractmethod
    async def explain_query(
        self,
        question: str,
        sql_query: str,
        model: Optional[str] = None
    ) -> str:
        """Generates a plain English, step-by-step breakdown of how the SQL resolves the user's intent.

        Args:
            question: The user's original question.
            sql_query: The generated SQL query.
            model: Model name parameter.

        Returns:
            str: Markdown explanation content.
        """
        pass
