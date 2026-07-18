import os
import tempfile

from app.llm import local_diagnostics as diag


def test_detect_gpu_backend_returns_known_value():
    assert diag.detect_gpu_backend() in ("cuda", "metal", "cpu")


def test_total_ram_bytes_is_positive_on_this_machine():
    ram = diag.total_ram_bytes()
    assert ram is not None
    assert ram > 0


def test_quantization_hint_recognizes_common_suffixes():
    assert diag.quantization_hint("llama-3-8b-Q4_K_M.gguf") is not None
    assert "4-bit" in diag.quantization_hint("llama-3-8b-Q4_K_M.gguf")
    assert diag.quantization_hint("llama-3-8b.F16.gguf") is not None
    assert diag.quantization_hint("mystery-model.gguf") is None


def test_diagnose_missing_path_reports_absent():
    result = diag.diagnose("")
    assert result.model_exists is False
    assert result.model_size_gb is None
    assert result.quantization_hint is None
    assert isinstance(result.llama_cpp_installed, bool)


def _sparse_file(suffix: str, size_bytes: int) -> str:
    """Create a file of exactly `size_bytes` without writing real data (fast,
    even for GB-scale sizes) — GB-level rounding needs realistic magnitudes."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    with open(path, "r+b") as f:
        f.truncate(size_bytes)
    return path


def test_diagnose_existing_file_reports_size():
    path = _sparse_file("-Q4_K_M.gguf", 500 * 1024 * 1024)  # 500 MiB
    try:
        result = diag.diagnose(path)
        assert result.model_exists is True
        assert result.model_size_gb is not None and result.model_size_gb > 0
        assert result.quantization_hint is not None
        assert result.gpu_backend in ("cuda", "metal", "cpu")
    finally:
        os.unlink(path)


def test_diagnose_sizing_warning_triggers_when_model_dwarfs_ram(monkeypatch):
    monkeypatch.setattr(diag, "total_ram_bytes", lambda: 2 * 1024**3)  # pretend 2 GiB of RAM
    path = _sparse_file(".gguf", int(1.9 * 1024**3))  # 1.9 GiB model -> 95% of "RAM"
    try:
        result = diag.diagnose(path)
        assert result.sizing_warning is not None
        assert "large" in result.sizing_warning.lower() or "swapping" in result.sizing_warning.lower()
    finally:
        os.unlink(path)


def test_diagnose_no_warning_when_model_fits_comfortably(monkeypatch):
    monkeypatch.setattr(diag, "total_ram_bytes", lambda: 32 * 1024**3)  # 32 GiB
    path = _sparse_file(".gguf", 100 * 1024 * 1024)  # 100 MiB model, tiny relative to 32 GiB
    try:
        result = diag.diagnose(path)
        assert result.sizing_warning is None
    finally:
        os.unlink(path)
