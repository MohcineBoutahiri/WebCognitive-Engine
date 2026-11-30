"""Chunking et embeddings locaux, sans base vectorielle."""

from .text_chunker import TextChunker
from .local_embedder import LocalEmbedder
from .vectorization_pipeline import VectorizationPipeline

__all__ = ["TextChunker", "LocalEmbedder", "VectorizationPipeline"]
