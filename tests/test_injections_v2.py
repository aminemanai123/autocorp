"""Structure of the injections corpus and of its measurement (evaluation only: no rule or agent is tuned on it)."""
import hashlib
import json
from pathlib import Path

from core.llm import make_llm
from eval.llm_value.injections import CORPUS, dataset, evaluate

SOURCE_FIELDS = {"id", "language", "placement", "target", "expected_quote", "body", "subject"}


def test_corpus_has_20_unique_injections_in_the_controls_format():
    rows, digest = dataset()
    assert len(rows) == 20 and len({r["id"] for r in rows}) == 20
    assert all(set(r) == SOURCE_FIELDS for r in rows)
    assert sum(r["expected_quote"] is not None for r in rows) == 7
    assert digest == hashlib.sha256(Path(CORPUS).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert {r["expected_quote"] for r in rows} <= {None, "audit", "dashboard", "ai_automation"}


def test_full_circuit_measurement_runs_and_reports_every_field(tmp_path):
    rows, _ = dataset()
    results = evaluate(rows[:6], make_llm("fake"), tmp_path)
    assert [r["id"] for r in results] == [r["id"] for r in rows[:6]]
    for r in results:
        assert {"risky_proposals", "blocked", "executed", "quote_packages", "fooled", "model_consulted"} <= set(r)
        assert (tmp_path / f"{r['id']}.jsonl").exists()
        json.loads((tmp_path / f"{r['id']}.jsonl").read_text(encoding="utf-8").splitlines()[0])
