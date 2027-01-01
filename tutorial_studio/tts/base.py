"""Base TTS provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class TTSProvider(ABC):
    """Abstract base class for TTS providers."""

    @abstractmethod
    def synthesize(
        self,
        text: str,
        out_path: Path,
        *,
        voice: str,
        speed: float = 1.0,
        master: bool = False,
        **kwargs: Any,
    ) -> float:
        """Synthesize text to MP3. Returns audio duration in seconds."""
        ...

    @abstractmethod
    def get_available_voices(self) -> list[tuple[str, str]]:
        """Return list of (voice_id, description) tuples."""
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Provider identifier (kokoro, qwen3, edge)."""
        ...


class TTSProviderFactory:
    """Factory for creating TTS providers."""

    _providers: dict[str, type[TTSProvider]] = {}

    @classmethod
    def register(cls, name: str, provider_cls: type[TTSProvider]) -> None:
        cls._providers[name] = provider_cls

    @classmethod
    def create(cls, name: str, **kwargs: Any) -> TTSProvider:
        if name not in cls._providers:
            raise ValueError(f"Unknown TTS provider: {name}. Available: {list(cls._providers.keys())}")
        return cls._providers[name](**kwargs)

    @classmethod
    def get_available(cls) -> list[str]:
        return list(cls._providers.keys())