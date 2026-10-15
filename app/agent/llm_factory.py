import os
import json
import logging
from typing import Optional, Any
from app.config import get_settings

logger = logging.getLogger("gst_assistant.llm_factory")


def get_llm():
    """
    Factory creating the configured LangChain chat model.
    Supports Ollama, Gemini, OpenAI, Groq, or Smart Rule-Based Fallback.
    """
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()
    api_key = settings.resolved_api_key

    # 1. Ollama (100% Free & Local)
    if provider == "ollama":
        try:
            try:
                from langchain_ollama import ChatOllama
            except ImportError:
                from langchain_community.chat_models import ChatOllama
            logger.info(f"Using local Ollama with model {settings.LLM_MODEL} at {settings.OLLAMA_BASE_URL}")
            return ChatOllama(
                model=settings.LLM_MODEL,
                base_url=settings.OLLAMA_BASE_URL,
                temperature=0.0
            )
        except Exception as e:
            logger.warning(f"Could not initialize ChatOllama ({e}).")

    # 2. Google Gemini (Free tier with Google AI Studio key)
    elif provider == "gemini":
        if api_key:
            try:
                from langchain_google_genai import ChatGoogleGenerativeAI
                logger.info(f"Using Google Gemini model {settings.LLM_MODEL}")
                return ChatGoogleGenerativeAI(
                    model=settings.LLM_MODEL,
                    google_api_key=api_key,
                    temperature=0.0
                )
            except Exception as e:
                logger.warning(f"Could not initialize ChatGoogleGenerativeAI ({e}).")
        else:
            logger.warning("LLM_PROVIDER is 'gemini' but no API key was provided.")

    # 3. OpenAI (Pay-as-you-go)
    elif provider == "openai":
        if api_key:
            try:
                from langchain_openai import ChatOpenAI
                logger.info(f"Using OpenAI model {settings.LLM_MODEL}")
                return ChatOpenAI(
                    model=settings.LLM_MODEL,
                    api_key=api_key,
                    temperature=0.0
                )
            except Exception as e:
                logger.warning(f"Could not initialize ChatOpenAI ({e}).")
        else:
            logger.warning("LLM_PROVIDER is 'openai' but no OPENAI_API_KEY was provided.")

    # 4. Groq (Fast Free Tier)
    elif provider == "groq":
        if api_key:
            try:
                from langchain_openai import ChatOpenAI
                logger.info("Using Groq OpenAI-compatible chat model")
                return ChatOpenAI(
                    model=settings.LLM_MODEL,
                    api_key=api_key,
                    base_url="https://api.groq.com/openai/v1",
                    temperature=0.0
                )
            except Exception as e:
                logger.warning(f"Could not initialize Groq client ({e}).")

    # Fallback to None (smart template generation handles synthesis without crash)
    logger.info("No active external LLM connection. Operating in grounded deterministic mode.")
    return None
