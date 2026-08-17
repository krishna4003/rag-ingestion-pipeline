"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration for the ingestion pipeline."""

    # Application
    app_name: str = "rag-ingestion-pipeline"
    app_env: str = "development"
    log_level: str = "INFO"

    # API Server
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Qdrant
    vector_store_provider: str = "mock"  # "qdrant" for production, "mock" for local dev
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_api_key: str = ""

    # Embeddings
    embedding_provider: str = "mock"  # "openai" for real embeddings, "mock" for local testing
    embedding_api_url: str = "http://localhost:11434/v1"
    embedding_api_key: str = "mock-key"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    # Chunking
    chunk_size: int = 512
    chunk_overlap: int = 64
    max_chunk_size: int = 1024

    # Processing
    max_concurrent_ingestions: int = 10
    max_file_size_mb: int = 100

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
