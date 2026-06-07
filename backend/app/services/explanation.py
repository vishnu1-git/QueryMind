from app.services.llm.base import BaseLLMProvider

class QueryExplanationService:
    @staticmethod
    async def explain(question: str, sql_query: str, llm_provider: BaseLLMProvider, model: str = None) -> str:
        """Invokes the selected LLM provider to generate a human-readable explanation of the SQL query."""
        explanation = await llm_provider.explain_query(question, sql_query, model=model)
        return explanation
