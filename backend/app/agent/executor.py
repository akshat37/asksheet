"""Execute LLM-generated visualization code in an isolated subprocess.

Security note: the generated code is untrusted. Each run gets a fresh child
process (via `multiprocessing`'s "spawn" start method — a brand-new
interpreter, not a fork, so there's no copy-on-write state from the parent to
leak or corrupt) with a restricted namespace (no builtins beyond a safe
allowlist, so `import`/file/network access aren't reachable), a wall-clock
timeout enforced by terminating the process outright, and — where the OS
supports it — a soft address-space cap. This is a real OS-level security
boundary: a hung or crashing generated script can be killed/segfault without
taking down the API server or leaking state into the next request, which an
in-process thread cannot guarantee. It is still not a full container sandbox
(no network namespace, no filesystem jail) — see the plan for that follow-up.
"""
from __future__ import annotations

import multiprocessing as mp
import queue
import sys
import traceback
from dataclasses import dataclass

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

EXEC_TIMEOUT_SECONDS = 30  # includes child interpreter startup + import cost
_RESULT_GRACE_SECONDS = 5  # allow the queue's feeder thread to flush after exit
_TERMINATE_GRACE_SECONDS = 5

# Soft cap on the child's virtual address space, when the platform supports it
# (POSIX only; Windows has no equivalent stdlib knob). Best-effort, not a hard
# guarantee — see module docstring.
_MAX_MEMORY_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB

# A minimal, safe-ish builtins subset. `import` is unavailable because
# __import__ is not provided and __builtins__ is emptied.
_SAFE_BUILTINS = {
    "len": len, "range": range, "min": min, "max": max, "sum": sum,
    "abs": abs, "round": round, "sorted": sorted, "list": list, "dict": dict,
    "set": set, "tuple": tuple, "str": str, "int": int, "float": float,
    "bool": bool, "enumerate": enumerate, "zip": zip, "map": map,
    "filter": filter, "any": any, "all": all,
}


class ExecutionError(RuntimeError):
    def __init__(self, message: str, tb: str):
        super().__init__(message)
        self.tb = tb


@dataclass
class ExecResult:
    figure_json: str


def _apply_memory_limit() -> None:
    """Best-effort soft cap; silently a no-op on platforms without `resource`
    (e.g. Windows) or where the limit can't be raised/lowered."""
    if sys.platform == "win32":
        return
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (_MAX_MEMORY_BYTES, _MAX_MEMORY_BYTES))
    except (ImportError, ValueError, OSError):
        pass


def _run_in_subprocess(
    code: str,
    df: pd.DataFrame,
    sheets: dict[str, pd.DataFrame],
    result_queue: "mp.Queue",
) -> None:
    """Entry point for the child process. Must stay a module-level function
    so `multiprocessing`'s spawn start method can pickle a reference to it."""
    _apply_memory_limit()
    namespace: dict = {
        "__builtins__": _SAFE_BUILTINS,
        "df": df,
        "sheets": sheets,
        "pd": pd,
        "px": px,
        "go": go,
    }
    try:
        exec(compile(code, "<generated>", "exec"), namespace)  # noqa: S102
    except Exception:  # noqa: BLE001 - captured and surfaced to the parent
        result_queue.put(("error", "Generated code raised an exception.", traceback.format_exc()))
        return

    fig = namespace.get("fig")
    if fig is None:
        result_queue.put(
            ("error", "Generated code did not define a `fig` variable.", "No `fig` produced.")
        )
        return
    if not isinstance(fig, go.Figure):
        result_queue.put(
            ("error", "`fig` is not a Plotly figure.", f"Got type {type(fig).__name__}.")
        )
        return

    result_queue.put(("ok", fig.to_json()))


def execute_code(code: str, df: pd.DataFrame, sheets: dict[str, pd.DataFrame]) -> ExecResult:
    """Run `code` in an isolated subprocess, expecting it to define a Plotly
    figure named `fig`. Raises ExecutionError with the underlying traceback
    (or "Timeout" / a crash note) on any failure."""
    ctx = mp.get_context("spawn")
    result_queue: mp.Queue = ctx.Queue()
    process = ctx.Process(target=_run_in_subprocess, args=(code, df, sheets, result_queue))
    process.start()
    process.join(EXEC_TIMEOUT_SECONDS)

    if process.is_alive():
        process.terminate()
        process.join(_TERMINATE_GRACE_SECONDS)
        if process.is_alive():
            process.kill()
            process.join()
        raise ExecutionError(f"Code execution exceeded {EXEC_TIMEOUT_SECONDS}s.", tb="Timeout")

    try:
        status, *rest = result_queue.get(timeout=_RESULT_GRACE_SECONDS)
    except queue.Empty:
        raise ExecutionError(
            "Generated code crashed the execution process.",
            tb=f"Process exited with code {process.exitcode} without producing a result.",
        ) from None

    if status == "ok":
        return ExecResult(figure_json=rest[0])

    message, tb = rest
    raise ExecutionError(message, tb=tb)
