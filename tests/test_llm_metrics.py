import json

from app.services.llm_metrics_service import record_llm_call, track_llm_run, tracked


def ollama_response(generated: int, seconds: float) -> dict:
    return {
        "prompt_eval_count": 100,
        "prompt_eval_duration": 1_000_000_000,
        "eval_count": generated,
        "eval_duration": int(seconds * 1_000_000_000),
    }


def test_nested_runs_aggregate_and_print_once(capsys):
    @tracked("inner")
    def inner():
        record_llm_call("call B", ollama_response(50, 5), 5.5, False)

    @tracked("outer")
    def outer():
        record_llm_call("call A", ollama_response(100, 5), 6.0, True)
        inner()

    outer()

    output = capsys.readouterr().out
    assert output.count("===== LLM metrics") == 1
    assert "outer" in output
    assert "Generated tokens: 150" in output
    assert "Generation speed: 15.0 tok/s" in output


def test_missing_stats_report_not_available(capsys):
    with track_llm_run("empty"):
        record_llm_call("call", {}, 1.0)

    output = capsys.readouterr().out
    assert "Generation speed: n/a" in output


def test_metrics_written_to_file(tmp_path, monkeypatch, capsys):
    path = tmp_path / "metrics.jsonl"
    monkeypatch.setenv("LLM_METRICS_FILE", str(path))

    with track_llm_run("file run"):
        record_llm_call("call", ollama_response(40, 4), 4.2, False)

    record = json.loads(path.read_text(encoding="utf-8").strip())
    assert record["run"] == "file run"
    assert record["generated_tokens"] == 40
    assert record["generation_tokens_per_second"] == 10.0
