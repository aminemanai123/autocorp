from core.ledger import Ledger, read_jsonl, verify_chain


def test_chain_valid_and_tamper_detected(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    for i in range(5):
        led.append("event", i, {"n": i})
    entries = read_jsonl(tmp_path / "l.jsonl")
    assert verify_chain(entries) == (True, None)
    entries[2]["payload"]["n"] = 999
    ok, idx = verify_chain(entries)
    assert not ok and idx == 2
