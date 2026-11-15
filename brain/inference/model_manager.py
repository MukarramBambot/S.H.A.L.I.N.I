"""SHALINI Brain V2 — Local GGUF Model Manager.
Discovers, validates, inspects headers, and verifies local GGUF models
without downloading or executing untrusted files.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import os
import struct
import hashlib

# Standard models directory relative to project root
MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")

# GGUF Magic constants
GGUF_MAGIC = b"GGUF"
GGUF_VERSION_V1 = 1
GGUF_VERSION_V2 = 2
GGUF_VERSION_V3 = 3


@dataclass
class GGUFMetadata:
    path: str
    filename: str
    file_size_bytes: int
    file_size_mb: float
    is_valid_gguf: bool
    version: Optional[int] = None
    tensor_count: Optional[int] = None
    metadata_kv_count: Optional[int] = None
    architecture: Optional[str] = None
    error: Optional[str] = None


class GGUFModelManager:
    """Manages local GGUF model discovery, validation, and metadata extraction."""

    def __init__(self, models_dir: str = MODELS_DIR):
        self.models_dir = models_dir
        os.makedirs(self.models_dir, exist_ok=True)

    def discover_models(self) -> List[GGUFMetadata]:
        """Scan models directory and return metadata for all .gguf files."""
        discovered = []
        if not os.path.exists(self.models_dir):
            return discovered

        for root, _, files in os.walk(self.models_dir):
            for file in files:
                if file.lower().endswith(".gguf"):
                    full_path = os.path.join(root, file)
                    meta = self.inspect_model(full_path)
                    discovered.append(meta)
        return discovered

    def inspect_model(self, file_path: str) -> GGUFMetadata:
        """Inspect a file to verify if it is a valid GGUF file and read its header."""
        if not os.path.exists(file_path):
            return GGUFMetadata(
                path=file_path,
                filename=os.path.basename(file_path),
                file_size_bytes=0,
                file_size_mb=0.0,
                is_valid_gguf=False,
                error="File does not exist",
            )

        file_size = os.path.getsize(file_path)
        size_mb = round(file_size / (1024 * 1024), 2)

        if file_size < 24:
            return GGUFMetadata(
                path=file_path,
                filename=os.path.basename(file_path),
                file_size_bytes=file_size,
                file_size_mb=size_mb,
                is_valid_gguf=False,
                error="File too small to contain a GGUF header",
            )

        try:
            with open(file_path, "rb") as f:
                # Header: 4 bytes magic ('GGUF') + 4 bytes version (uint32)
                magic = f.read(4)
                if magic != GGUF_MAGIC:
                    return GGUFMetadata(
                        path=file_path,
                        filename=os.path.basename(file_path),
                        file_size_bytes=file_size,
                        file_size_mb=size_mb,
                        is_valid_gguf=False,
                        error=f"Invalid magic: expected {GGUF_MAGIC}, got {magic}",
                    )

                version = struct.unpack("<I", f.read(4))[0]
                if version not in (GGUF_VERSION_V1, GGUF_VERSION_V2, GGUF_VERSION_V3):
                    return GGUFMetadata(
                        path=file_path,
                        filename=os.path.basename(file_path),
                        file_size_bytes=file_size,
                        file_size_mb=size_mb,
                        is_valid_gguf=False,
                        version=version,
                        error=f"Unsupported GGUF version: {version}",
                    )

                # Next: tensor_count (uint64) and metadata_kv_count (uint64)
                tensor_count = struct.unpack("<Q", f.read(8))[0]
                metadata_kv_count = struct.unpack("<Q", f.read(8))[0]

                return GGUFMetadata(
                    path=file_path,
                    filename=os.path.basename(file_path),
                    file_size_bytes=file_size,
                    file_size_mb=size_mb,
                    is_valid_gguf=True,
                    version=version,
                    tensor_count=tensor_count,
                    metadata_kv_count=metadata_kv_count,
                )
        except Exception as e:
            return GGUFMetadata(
                path=file_path,
                filename=os.path.basename(file_path),
                file_size_bytes=file_size,
                file_size_mb=size_mb,
                is_valid_gguf=False,
                error=str(e),
            )

    @classmethod
    def validate_for_inference(cls, path, expected_sha256=None):
        """Check header, supported container version, and an optional publisher digest."""
        manager = cls(os.path.dirname(path))
        metadata = manager.inspect_model(path)
        if not metadata.is_valid_gguf:
            raise ValueError(f"Invalid GGUF {path}: {metadata.error}")
        if metadata.version not in (GGUF_VERSION_V2, GGUF_VERSION_V3) or not metadata.tensor_count:
            raise ValueError("Use a GGUF v2 or v3 model containing pretrained tensors.")
        if expected_sha256 and cls.compute_sha256(path) != expected_sha256.lower():
            raise ValueError(f"SHA-256 mismatch for {path}. Replace it with the verified publisher file.")
        return metadata

    @classmethod
    def compute_sha256(cls, file_path: str, chunk_size: int = 65536) -> str:
        """Compute SHA-256 checksum of a model file."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(chunk_size):
                hasher.update(chunk)
        return hasher.hexdigest()
