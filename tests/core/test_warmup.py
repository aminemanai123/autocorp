import os
import subprocess
import sys
from pathlib import Path

from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim

ROOT = Path(__file__).resolve().parents[2]


class WarmLLM:
    def warmup(self):
        return {"model": "m", "ok": True}

    def structured(self, *a, **k):
        return None


def test_warmup_is_logged_once_at_start():
    o = Orchestrator(StubSim(), State(), Ledger(), WarmLLM())
    o.run(1)
    warm = [e for e in o.ledger.entries if e.type == "llm_warmup"]
    assert len(warm) == 1 and warm[0].payload["ok"] and o.ledger.entries[1].type == "llm_warmup"


def test_no_warmup_entry_without_a_model():  # fake LLM: nothing to load
    o = Orchestrator(StubSim(), State(), Ledger(), llm=None)
    o.run(1)
    assert not [e for e in o.ledger.entries if e.type == "llm_warmup"]


def test_check_script_imports_without_pythonpath(tmp_path):
    code = (ROOT / "scripts" / "check_ollama.py").read_text(encoding="utf-8").split("llm = OllamaLLM()")[0]
    r = subprocess.run([sys.executable, "-c", f"__file__={str(ROOT / 'scripts' / 'check_ollama.py')!r}\n{code}"],
                       cwd=tmp_path, capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert r.returncode == 0, r.stderr
