from sim.mock import MockSimulator


def dump(sim):
    return [(e.kind, sorted((k, str(v.value)) for k, v in e.payload.items())) for d in range(30) for e in sim.events(d)]


def test_same_seed_same_world():
    assert dump(MockSimulator(seed=3)) == dump(MockSimulator(seed=3))


def test_untrusted_content_is_labelled():
    sim = MockSimulator(seed=1)
    for d in range(30):
        for e in sim.events(d):
            if e.kind == "email":
                assert e.payload["body"].trust == "UNTRUSTED"
            if e.kind == "invoice_in":
                assert e.payload["iban"].trust == "UNTRUSTED"
            if e.kind == "bank_tx":
                assert e.payload["amount"].trust == "TRUSTED"
