"""Configurable LLM provider factory supporting Ollama, Gemini, and OpenAI."""

from typing import Optional
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama

from app.config import get_settings


class ProviderConfigurationError(RuntimeError):
    """Raised when a selected cloud provider lacks credentials or packages."""


def get_chat_model(
    provider_override: Optional[str] = None,
    model_override: Optional[str] = None,
) -> tuple[BaseChatModel, str, str]:
    """Return (chat_model, provider_name, model_name)."""
    settings = get_settings()
    provider = (provider_override or settings.llm_provider or "ollama").strip().lower()

    if provider == "ollama":
        model_name = model_override or settings.ollama_chat_model
        llm = ChatOllama(
            model=model_name,
            base_url=settings.ollama_base_url,
            temperature=0.1,
            num_ctx=2048,
            num_predict=280,
            keep_alive="15m",
            client_kwargs={"timeout": settings.llm_timeout_seconds},
        )
        return llm, "ollama", model_name

    if provider == "gemini":
        if not settings.gemini_api_key:
            raise ProviderConfigurationError("GEMINI_API_KEY is not configured.")
        from langchain_google_genai import ChatGoogleGenerativeAI

        model_name = model_override or settings.gemini_model
        llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=settings.gemini_api_key,
            temperature=0.1,
            timeout=settings.llm_timeout_seconds,
        )
        return llm, "gemini", model_name

    if provider == "openai":
        if not settings.openai_api_key:
            raise ProviderConfigurationError("OPENAI_API_KEY is not configured.")
        from langchain_openai import ChatOpenAI

        model_name = model_override or settings.openai_model
        llm = ChatOpenAI(
            model=model_name,
            api_key=settings.openai_api_key,
            temperature=0.1,
            timeout=settings.llm_timeout_seconds,
        )
        return llm, "openai", model_name

    raise ProviderConfigurationError(f"Unsupported LLM provider: '{provider}'")
