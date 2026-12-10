# -*- coding: utf-8 -*-
"""Collect Ollama timing and token statistics and print a per-run summary.

Ollama reports eval_count/eval_duration (generated tokens, including thinking
tokens) and prompt_eval_count/prompt_eval_duration for every response. Calls
made inside a tracked run are aggregated and printed once when the outermost
run finishes. Set LLM_METRICS_FILE to also append each summary as a JSON line.
"""

import functools
import json
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

NANOSECONDS = 1_000_000_000

_active_trackers: ContextVar[tuple["LLMRunTracker", ...]] = ContextVar(
    "llm_active_trackers", default=()
)


@dataclass
class LLMCallMetrics:
    label: str
    thinking: bool | None
    prompt_tokens: int
    generated_tokens: int
    prompt_seconds: float
    generation_seconds: float
    wall_seconds: float


def _number(data: dict, key: str) -> float:
    value = data.get(key) if isinstance(data, dict) else None
    return float(value) if isinstance(value, (int, float)) else 0.0


def tokens_per_second(tokens: float, seconds: float) -> float | None:
    return tokens / seconds if tokens > 0 and seconds > 0 else None


def _format_rate(rate: float | None) -> str:
    return "n/a" if rate is None else f"{rate:.1f}"


@dataclass
class LLMRunTracker:
    name: str
    calls: list[LLMCallMetrics] = field(default_factory=list)
    wall_seconds: float = 0.0

    def summary(self) -> dict:
        prompt_tokens = sum(call.prompt_tokens for call in self.calls)
        generated_tokens = sum(call.generated_tokens for call in self.calls)
        generation_seconds = sum(call.generation_seconds for call in self.calls)
        prompt_seconds = sum(call.prompt_seconds for call in self.calls)
        return {
            "run": self.name,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total_seconds": round(self.wall_seconds, 2),
            "llm_calls": len(self.calls),
            "llm_seconds": round(sum(call.wall_seconds for call in self.calls), 2),
            "prompt_tokens": prompt_tokens,
            "generated_tokens": generated_tokens,
            "generation_tokens_per_second": tokens_per_second(
                generated_tokens, generation_seconds
            ),
            "prompt_tokens_per_second": tokens_per_second(
                prompt_tokens, prompt_seconds
            ),
            "end_to_end_tokens_per_second": tokens_per_second(
                generated_tokens, self.wall_seconds
            ),
            "calls": [asdict(call) for call in self.calls],
        }

    def format_report(self) -> str:
        data = self.summary()
        lines = [
            f"===== LLM metrics: {self.name} =====",
            f"Total time: {data['total_seconds']:.1f} s "
            f"(LLM calls: {data['llm_calls']}, LLM time: {data['llm_seconds']:.1f} s)",
            f"Prompt tokens: {data['prompt_tokens']} | "
            f"Generated tokens: {data['generated_tokens']} (including thinking)",
            f"Generation speed: {_format_rate(data['generation_tokens_per_second'])} tok/s | "
            f"Prompt processing: {_format_rate(data['prompt_tokens_per_second'])} tok/s | "
            f"End-to-end: {_format_rate(data['end_to_end_tokens_per_second'])} tok/s",
        ]
        for call in self.calls:
            thinking = "" if call.thinking is None else (
                " [thinking]" if call.thinking else " [no thinking]"
            )
            rate = tokens_per_second(call.generated_tokens, call.generation_seconds)
            lines.append(
                f"  - {call.label}{thinking}: {call.wall_seconds:.1f} s, "
                f"{call.prompt_tokens} prompt / {call.generated_tokens} generated tokens, "
                f"{_format_rate(rate)} tok/s"
            )
        return "\n".join(lines)


def record_llm_call(
    label: str,
    response_data: dict | None,
    wall_seconds: float,
    thinking: bool | None = None,
) -> None:
    """Add one Ollama response to every active tracker (no-op outside a run)."""
    trackers = _active_trackers.get()
    if not trackers:
        return
    data = response_data if isinstance(response_data, dict) else {}
    call = LLMCallMetrics(
        label=label,
        thinking=thinking,
        prompt_tokens=int(_number(data, "prompt_eval_count")),
        generated_tokens=int(_number(data, "eval_count")),
        prompt_seconds=_number(data, "prompt_eval_duration") / NANOSECONDS,
        generation_seconds=_number(data, "eval_duration") / NANOSECONDS,
        wall_seconds=wall_seconds,
    )
    for tracker in trackers:
        tracker.calls.append(call)


def _write_metrics_file(tracker: LLMRunTracker) -> None:
    path = os.getenv("LLM_METRICS_FILE", "").strip()
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(tracker.summary(), ensure_ascii=False) + "\n")
    except OSError as error:
        print(f"Could not write LLM metrics to {path}: {error}")


@contextmanager
def track_llm_run(name: str):
    """Aggregate LLM calls made inside the block; print when outermost run ends."""
    parents = _active_trackers.get()
    tracker = LLMRunTracker(name)
    token = _active_trackers.set(parents + (tracker,))
    started = time.perf_counter()
    try:
        yield tracker
    finally:
        tracker.wall_seconds = time.perf_counter() - started
        _active_trackers.reset(token)
        if not parents:
            print(tracker.format_report())
            _write_metrics_file(tracker)


def tracked(name: str):
    """Decorator form of track_llm_run for service and route functions."""
    def decorator(function):
        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            with track_llm_run(name):
                return function(*args, **kwargs)
        return wrapper
    return decorator
