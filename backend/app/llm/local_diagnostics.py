"""System diagnostics for running a local llama.cpp model: GPU backend guess,
available RAM, and model-size sizing warnings.

These are heuristics, not certainties. Reliably reading back which backend a
specific llama-cpp-python wheel was actually compiled with isn't exposed in a
stable, documented way across versions — what's implemented here is what can
be checked portably: an NVIDIA GPU via `nvidia-smi`, Apple Silicon (Metal is
effectively always available there), otherwise assume CPU-only.
"""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
from dataclasses import dataclass

_BYTES_PER_GB = 1024**3

# Common GGUF quantization suffixes, used only to give a one-line hint about
# what a filename's suffix implies for size/quality tradeoff.
_QUANTIZATION_HINTS = {
    "q2_k": "~2-bit — smallest, noticeably lower quality",
    "q3_k": "~3-bit — small, some quality loss",
    "q4_k_m": "~4-bit (K-quant, medium) — a common balanced default",
    "q4_k_s": "~4-bit (K-quant, small) — smaller than Q4_K_M, slightly lower quality",
    "q4_0": "~4-bit — small, common baseline quality/size tradeoff",
    "q5_k_m": "~5-bit (K-quant, medium) — good quality/size balance",
    "q5_0": "~5-bit — better quality than Q4, larger",
    "q6_k": "~6-bit — close to source quality, larger file",
    "q8_0": "~8-bit — near-lossless, largest common quantization",
    "f16": "16-bit float — full precision, largest, no quantization loss",
}


def detect_gpu_backend() -> str:
    """Best-effort: "cuda", "metal", or "cpu"."""
    if shutil.which("nvidia-smi") is not None:
        return "cuda"
    if platform.system() == "Darwin" and platform.machine() in ("arm64", "aarch64"):
        return "metal"
    return "cpu"


def total_ram_bytes() -> int | None:
    """Cross-platform total system RAM without adding a dependency like
    psutil. Returns None if it can't be determined."""
    if platform.system() == "Windows":
        try:
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            if not kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return None
            return int(stat.ullTotalPhys)
        except Exception:  # noqa: BLE001 - best-effort diagnostics, never fatal
            return None

    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
        page_count = os.sysconf("SC_PHYS_PAGES")
        return page_size * page_count
    except (ValueError, AttributeError, OSError):
        return None


def quantization_hint(model_path: str) -> str | None:
    name = os.path.basename(model_path).lower()
    for suffix, hint in _QUANTIZATION_HINTS.items():
        if suffix in name:
            return hint
    return None


@dataclass
class LocalModelDiagnostics:
    llama_cpp_installed: bool
    gpu_backend: str
    model_path: str
    model_exists: bool
    model_size_gb: float | None
    total_ram_gb: float | None
    sizing_warning: str | None
    quantization_hint: str | None


def diagnose(model_path: str) -> LocalModelDiagnostics:
    try:
        import llama_cpp  # noqa: F401

        llama_cpp_installed = True
    except ImportError:
        llama_cpp_installed = False

    model_exists = bool(model_path) and os.path.isfile(model_path)
    model_size_gb = (
        round(os.path.getsize(model_path) / _BYTES_PER_GB, 2) if model_exists else None
    )

    ram_bytes = total_ram_bytes()
    total_ram_gb = round(ram_bytes / _BYTES_PER_GB, 2) if ram_bytes else None

    sizing_warning = None
    if model_size_gb is not None and total_ram_gb:
        ratio = model_size_gb / total_ram_gb
        if ratio > 0.8:
            sizing_warning = (
                f"This model ({model_size_gb} GB) is very large relative to available RAM "
                f"({total_ram_gb} GB) — expect heavy swapping or an out-of-memory failure. "
                "Consider a smaller quantization (e.g. Q4_K_M) or a smaller parameter model."
            )
        elif ratio > 0.5:
            sizing_warning = (
                f"This model ({model_size_gb} GB) uses a large share of available RAM "
                f"({total_ram_gb} GB) — close other applications before running it."
            )

    return LocalModelDiagnostics(
        llama_cpp_installed=llama_cpp_installed,
        gpu_backend=detect_gpu_backend(),
        model_path=model_path,
        model_exists=model_exists,
        model_size_gb=model_size_gb,
        total_ram_gb=total_ram_gb,
        sizing_warning=sizing_warning,
        quantization_hint=quantization_hint(model_path) if model_path else None,
    )
