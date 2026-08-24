"""Settings and provider factory functions.

This module is the ONLY place a concrete VectorStore/EmbeddingProvider backend is
chosen. IndexService and everything above it depend only on the Protocols in
vectorstore/base.py and embeddings/base.py - swapping backends means adding a branch
here, nothing else.
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from obsidian_ai.embeddings.base import EmbeddingProvider
from obsidian_ai.vectorstore.base import VectorStore


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    vault_path: Path
    lancedb_path: Path = Path("./data/vault-index")
    state_db_path: Path = Path("./data/index_state.db")
    log_file_path: Path = Path("./data/server.log")
    write_lock_path: Path = Path("./data/write.lock")

    ollama_host: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"
    embedding_dim: int = 768

    watch_debounce_ms: int = 400

    vector_store_backend: str = "lancedb"
    embedding_backend: str = "ollama"

    # Best-effort Google Drive for Desktop sync status in get_status (see
    # indexing/drive_sync_status.py). Reads Drive's undocumented local database, so
    # this exists as a kill switch in case a future Drive update makes it misbehave.
    drive_sync_status_enabled: bool = True

    # A compact list of the vault's files, appended to read_note's tool description at
    # startup (see vault_map.py). Claude Desktop discards the MCP `instructions` field
    # and does not auto-load resources, so a tool description is the only surface that
    # reaches the model before its first tool call - measured 2026-08-24. Costs ~666
    # tokens per chat on a 76-file vault; set false to stop paying that.
    vault_map_enabled: bool = True
    # Above this many files the map degrades to folder names plus counts, rather than
    # putting an unbounded path list into every chat's context.
    vault_map_max_paths: int = 300


def get_vector_store(settings: Settings) -> VectorStore:
    if settings.vector_store_backend == "lancedb":
        from obsidian_ai.vectorstore.lancedb_store import LanceDBVectorStore

        return LanceDBVectorStore(settings.lancedb_path, dimension=settings.embedding_dim)
    raise ValueError(f"unknown vector_store_backend: {settings.vector_store_backend!r}")


def get_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_backend == "ollama":
        from obsidian_ai.embeddings.ollama_provider import OllamaEmbeddingProvider

        return OllamaEmbeddingProvider(
            host=settings.ollama_host,
            model=settings.embedding_model,
            dimension=settings.embedding_dim,
        )
    raise ValueError(f"unknown embedding_backend: {settings.embedding_backend!r}")
