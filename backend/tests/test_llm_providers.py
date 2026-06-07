import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.llm import get_llm_provider
from app.services.llm.openai import OpenAIProvider
from app.services.llm.gemini import GeminiProvider
from app.services.llm.mock import MockLLMProvider
from app.config import settings

def test_get_llm_provider_factory():
    p_mock = get_llm_provider("mock")
    assert isinstance(p_mock, MockLLMProvider)

    p_openai = get_llm_provider("openai")
    assert isinstance(p_openai, OpenAIProvider)

    p_gemini = get_llm_provider("gemini")
    assert isinstance(p_gemini, GeminiProvider)

    with pytest.raises(ValueError):
        get_llm_provider("unknown_vendor")

@pytest.mark.asyncio
async def test_mock_provider_sql_generation():
    provider = MockLLMProvider()
    res = await provider.generate_sql(
        question="Find customer orders",
        schema_context="mock schema",
        dialect="sqlite"
    )
    assert "customers" in res["sql"]
    assert "orders" in res["sql"]

@pytest.mark.asyncio
async def test_mock_provider_explanation():
    provider = MockLLMProvider()
    sql = "SELECT name, price FROM products ORDER BY price DESC;"
    explanation = await provider.explain_query("Show expensive products", sql)
    assert "expensive products" in explanation

@pytest.mark.asyncio
async def test_openai_provider_missing_key():
    provider = OpenAIProvider()
    with patch.object(settings, "OPENAI_API_KEY", "sk-PASTE_YOUR_REAL_KEY_HERE"):
        with pytest.raises(ValueError):
            await provider.generate_sql("test question", "context", "sqlite")

@pytest.mark.asyncio
@patch("httpx.AsyncClient")
async def test_openai_provider_mocked_http_call(mock_client_class):
    mock_client = AsyncMock()
    mock_client_class.return_value.__aenter__.return_value = mock_client
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": '{"sql": "SELECT * FROM customers;"}'
                }
            }
        ],
        "usage": {
            "prompt_tokens": 15,
            "completion_tokens": 10
        }
    }
    mock_client.post.return_value = mock_response

    provider = OpenAIProvider()
    with patch.object(settings, "OPENAI_API_KEY", "sk-valid-api-key"):
        res = await provider.generate_sql("question", "context", "sqlite")
        assert res["sql"] == "SELECT * FROM customers;"
        assert res["prompt_tokens"] == 15

@pytest.mark.asyncio
@patch("httpx.AsyncClient")
async def test_gemini_provider_mocked_http_call(mock_client_class):
    mock_client = AsyncMock()
    mock_client_class.return_value.__aenter__.return_value = mock_client
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": '{"sql": "SELECT name FROM products;"}'}
                    ]
                }
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 20,
            "candidatesTokenCount": 15
        }
    }
    mock_client.post.return_value = mock_response

    provider = GeminiProvider()
    with patch.object(settings, "GEMINI_API_KEY", "valid-gemini-key"):
        res = await provider.generate_sql("question", "context", "sqlite")
        assert res["sql"] == "SELECT name FROM products;"
        assert res["prompt_tokens"] == 20
