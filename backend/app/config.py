# Application configuration management using Pydantic Settings.
import os
import shutil
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

# Base backend directory
BACKEND_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = BACKEND_DIR.parent
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


class Settings(BaseSettings):
    """Configuration settings for University Policy Assistant."""

    # LLM Configuration (Anthropic Claude API)
    ANTHROPIC_API_KEY: Optional[str] = Field(default=None, description="Anthropic API Key")
    ANTHROPIC_MODEL: str = Field(default="claude-3-5-sonnet-20241022", description="Claude model identifier")
    # New Gemini configuration
    GEMINI_API_KEY: Optional[str] = Field(default=None, description="Google Gemini API Key")
    GEMINI_MODEL: Optional[str] = Field(default=None, description="Gemini model identifier (optional, will auto-select if not set)")
    GEMINI_BACKUP_MODEL: Optional[str] = Field(default=None, description="Optional backup Gemini model identifier")
    GROQ_API_KEY: Optional[str] = Field(default=None, description="Groq API Key")
    GROQ_MODEL: str = Field(default=DEFAULT_GROQ_MODEL, description="Groq model identifier")
    # LLM provider configuration
    LLM_PROVIDER: str = Field(default="ollama", description="LLM provider: 'groq', 'gemini', 'anthropic' or 'ollama'")
    # Ollama configuration (local inference)
    OLLAMA_BASE_URL: str = Field(default="http://127.0.0.1:11434", description="Base URL for local Ollama server")
    OLLAMA_MODEL: str = Field(default="qwen2.5:3b", description="Ollama model identifier")

    # Server Configuration
    HOST: str = Field(default="127.0.0.1", description="FastAPI host")
    PORT: int = Field(default=8000, description="FastAPI port")
    FRONTEND_ORIGIN: str = Field(default="http://localhost:5174", description="Allowed CORS origin")

    # Storage Paths
    DATABASE_PATH: str = Field(default="storage/policy_assistant.db", description="Path to SQLite DB")
    DOCUMENT_STORAGE_DIR: str = Field(default="data/documents", description="Directory to store uploaded PDFs")
    FAISS_INDEX_DIR: str = Field(default="storage/faiss_index", description="Directory to store FAISS vector indices")

    # Embedding Settings
    EMBEDDING_MODEL_NAME: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        description="Pretrained Sentence Transformer model"
    )
    EMBEDDING_BATCH_SIZE: int = Field(default=32, description="Batch size for embedding generation")
    EMBEDDING_DIMENSION: int = Field(default=384, description="Embedding dimension for all-MiniLM-L6-v2")

    # Text Chunking Settings
    CHUNK_SIZE: int = Field(default=600, description="Target character size for text chunks")
    CHUNK_OVERLAP: int = Field(default=100, description="Character overlap between consecutive chunks")

    # Retrieval & RAG Settings
    RETRIEVAL_TOP_K: int = Field(default=6, description="Number of top chunks to retrieve")
    SIMILARITY_THRESHOLD: float = Field(default=0.22, description="Minimum cosine similarity cutoff")

    # Limits & Timeouts
    MAX_UPLOAD_SIZE_MB: int = Field(default=25, description="Maximum allowed PDF upload size in megabytes")
    REQUEST_TIMEOUT_SECONDS: int = Field(default=300, description="LLM API request timeout in seconds")

    # OCR Settings
    TESSERACT_CMD: Optional[str] = Field(default=None, description="Path to Tesseract OCR executable")
    TESSERACT_LANG: str = Field(default="eng", description="Language for OCR extraction")

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def abs_database_path(self) -> Path:
        """Get absolute path to SQLite database and ensure parent directory exists."""
        p = Path(self.DATABASE_PATH)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def abs_document_storage_dir(self) -> Path:
        """Get absolute path to PDF storage and ensure directory exists."""
        p = Path(self.DOCUMENT_STORAGE_DIR)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def abs_faiss_index_dir(self) -> Path:
        """Get absolute path to FAISS index directory and ensure directory exists."""
        p = Path(self.FAISS_INDEX_DIR)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def is_claude_available(self) -> bool:
        """Determine whether a functional Anthropic API key is provided."""
        return bool(self.ANTHROPIC_API_KEY and self.ANTHROPIC_API_KEY.strip().startswith("sk-ant-"))

    @property
    def is_gemini_available(self) -> bool:
        """Determine whether a Gemini API key is provided."""
        return bool(self.GEMINI_API_KEY)

    @property
    def is_groq_available(self) -> bool:
        """Determine whether a Groq API key is provided."""
        return bool(self.GROQ_API_KEY)

    @property
    def is_provider_available(self) -> bool:
        """Check that the selected LLM provider is available.
        Ollama does not require an API key, so it is always considered available.
        """
        provider = self.LLM_PROVIDER.lower()
        if provider == "gemini":
            return self.is_gemini_available
        elif provider == "anthropic":
            return self.is_claude_available
        elif provider == "groq":
            return self.is_groq_available
        elif provider == "ollama":
            return True
        return False

    def resolve_tesseract_path(self) -> Optional[str]:
        """Detect Tesseract executable location on Windows or PATH."""
        if self.TESSERACT_CMD and os.path.exists(self.TESSERACT_CMD):
            return self.TESSERACT_CMD

        # Check standard Windows paths
        standard_windows_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe")
        ]
        for sp in standard_windows_paths:
            if os.path.exists(sp):
                return sp

        # Check system PATH
        which_path = shutil.which("tesseract")
        if which_path:
            return which_path

        return None


# Global singleton settings
settings = Settings()
