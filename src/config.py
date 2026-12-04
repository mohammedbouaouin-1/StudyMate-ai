import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    llm_provider: str = "mock"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    database_path: Path = PROJECT_ROOT / "data/studymate.db"
    upload_dir: Path = PROJECT_ROOT / "data/uploads"
    max_file_size_mb: int = 20
    max_context_chars: int = 12000


def _get_env_or_secret(key: str, default: str) -> str:
    env_val = os.getenv(key)
    if env_val is not None and env_val != "":
        return env_val
    try:
        import streamlit as st
        from streamlit.errors import StreamlitAPIException

        try:
            secret_val = st.secrets.get(key)
            if secret_val is not None and str(secret_val) != "":
                return str(secret_val)
        except (FileNotFoundError, KeyError, RuntimeError, StreamlitAPIException):
            return default
    except ImportError:
        return default
    return default


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    settings = Settings(
        llm_provider=_get_env_or_secret("LLM_PROVIDER", "mock"),
        gemini_api_key=_get_env_or_secret("GEMINI_API_KEY", ""),
        gemini_model=_get_env_or_secret("GEMINI_MODEL", "gemini-3.8-flash"),
        ollama_base_url=_get_env_or_secret("OLLAMA_BASE_URL", "http://localhost:11434"),
        ollama_model=_get_env_or_secret("OLLAMA_MODEL", "llama3.1"),
        database_path=PROJECT_ROOT / _get_env_or_secret("DATABASE_PATH", "data/studymate.db"),
        upload_dir=PROJECT_ROOT / _get_env_or_secret("UPLOAD_DIR", "data/uploads"),
        max_file_size_mb=int(_get_env_or_secret("MAX_FILE_SIZE_MB", "20")),
        max_context_chars=int(_get_env_or_secret("MAX_CONTEXT_CHARS", "12000")),
    )
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    return settings
