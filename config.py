import logging
import os
import time

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from dotenv import load_dotenv
from openai import AuthenticationError, AzureOpenAI

load_dotenv()

logger = logging.getLogger(__name__)

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = os.getenv(
    "AZURE_OPENAI_API_KEY"
)  # Optional — Entra ID used if blank
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")

_env_problems_cache: list[str] | None = None


def _check_env() -> list[str]:
    """Return a list of configuration problems, empty if everything is OK."""
    problems: list[str] = []
    if not AZURE_OPENAI_ENDPOINT:
        problems.append(
            "AZURE_OPENAI_ENDPOINT is not set. "
            "Copy .env.example to .env and fill in your endpoint."
        )
    if not AZURE_OPENAI_API_KEY:
        try:
            DefaultAzureCredential().get_token(
                "https://cognitiveservices.azure.com/.default"
            )
        except Exception:
            problems.append(
                "No API key or Entra ID credentials found. "
                "Set AZURE_OPENAI_API_KEY in .env, or run az login first."
            )
    return problems


def validate_env() -> list[str]:
    """Cached wrapper — runs the real check only once per process."""
    global _env_problems_cache
    if _env_problems_cache is None:
        _env_problems_cache = _check_env()
    return _env_problems_cache


_openai_client: AzureOpenAI | None = None


def get_openai_client() -> AzureOpenAI:
    global _openai_client
    if _openai_client is not None:
        return _openai_client

    if not AZURE_OPENAI_ENDPOINT:
        raise ValueError("AZURE_OPENAI_ENDPOINT must be set in .env")

    # If an API key is provided, use it; otherwise use Entra ID (az login)
    if AZURE_OPENAI_API_KEY:
        _openai_client = AzureOpenAI(
            azure_endpoint=AZURE_OPENAI_ENDPOINT,
            api_key=AZURE_OPENAI_API_KEY,
            api_version=AZURE_OPENAI_API_VERSION,
        )
        return _openai_client

    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    _openai_client = AzureOpenAI(
        azure_endpoint=AZURE_OPENAI_ENDPOINT,
        azure_ad_token_provider=token_provider,
        api_version=AZURE_OPENAI_API_VERSION,
    )
    return _openai_client


def call_openai(client: AzureOpenAI, retries: int = 3, backoff: float = 2.0, **kwargs):
    """Call chat.completions.create with retry on transient 401 (RBAC propagation)."""
    for attempt in range(retries):
        try:
            return client.chat.completions.create(**kwargs)
        except AuthenticationError as e:
            if attempt < retries - 1 and "PermissionDenied" in str(e):
                wait = backoff * (attempt + 1)
                logger.warning(
                    f"401 PermissionDenied, retrying in {wait}s (attempt {attempt + 1}/{retries})"
                )
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Unreachable")
