import pytest
from app.services.explanation import QueryExplanationService
from app.services.llm.mock import MockLLMProvider

@pytest.mark.asyncio
async def test_explain_query_select():
    provider = MockLLMProvider()
    # Remove 'price' keyword to test fallback path
    sql = "SELECT id, name FROM products LIMIT 10;"
    explanation = await QueryExplanationService.explain(
        question="Show me some products",
        sql_query=sql,
        llm_provider=provider
    )
    assert "product catalogs" in explanation
    assert "10 rows" in explanation

@pytest.mark.asyncio
async def test_explain_query_join():
    provider = MockLLMProvider()
    sql = "SELECT * FROM customers c JOIN orders o ON c.id = o.customer_id;"
    explanation = await QueryExplanationService.explain(
        question="Show customer orders",
        sql_query=sql,
        llm_provider=provider
    )
    assert "list of customers" in explanation
    assert "orders" in explanation

@pytest.mark.asyncio
async def test_explain_query_reviews():
    provider = MockLLMProvider()
    sql = "SELECT * FROM products p JOIN reviews r ON p.id = r.product_id;"
    explanation = await QueryExplanationService.explain(
        question="Show reviews",
        sql_query=sql,
        llm_provider=provider
    )
    assert "product ratings" in explanation
    assert "reviews" in explanation

@pytest.mark.asyncio
async def test_explain_query_default():
    provider = MockLLMProvider()
    sql = "SELECT * FROM unknown_table;"
    explanation = await QueryExplanationService.explain(
        question="what is this",
        sql_query=sql,
        llm_provider=provider
    )
    assert "product catalogs" in explanation
