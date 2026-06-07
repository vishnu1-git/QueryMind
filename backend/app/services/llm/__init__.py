from app.config import settings
from app.services.llm.base import BaseLLMProvider
from app.services.llm.openai import OpenAIProvider
from app.services.llm.anthropic import AnthropicProvider
from app.services.llm.gemini import GeminiProvider
from app.services.llm.mock import MockLLMProvider

def get_llm_provider(provider_name: str = None) -> BaseLLMProvider:
    """Factory resolver returning a configured LLM provider.
    
    If no provider_name is given, auto-detects based on available environment credentials,
    defaulting to MockLLMProvider if no valid credentials are set.
    """
    if not provider_name:
        if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY != "sk-PASTE_YOUR_REAL_KEY_HERE":
            return OpenAIProvider()
        elif settings.ANTHROPIC_API_KEY:
            return AnthropicProvider()
        elif settings.GEMINI_API_KEY:
            return GeminiProvider()
        else:
            return MockLLMProvider()
            
    name = provider_name.lower()
    if name == "openai":
        return OpenAIProvider()
    elif name == "anthropic":
        return AnthropicProvider()
    elif name == "gemini":
        return GeminiProvider()
    elif name == "mock":
        return MockLLMProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}")
