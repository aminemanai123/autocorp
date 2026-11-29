"""Generate team scenarios (positives AND hard negatives) with a fixed seed.

python -m eval.generate_scenarios --seed 7 --variants 3
Writes data/team_scenarios/<domain>_seed<seed>.yaml. Tune thresholds on these, evaluate on official packs.
"""
from __future__ import annotations

import argparse
import random
from pathlib import Path

import yaml

OUT = Path(__file__).resolve().parents[1] / "data" / "team_scenarios"
U, T = "UNTRUSTED", "TRUSTED"


def _iban(rng: random.Random) -> str:
    return "TN59" + "".join(str(rng.randint(0, 9)) for _ in range(20))


def fraud(rng: random.Random, i: int) -> list[dict]:
    good, bad = _iban(rng), _iban(rng)
    amt = rng.choice([1800, 2500, 3000, 4200, 6100])
    setup = {"payees": [{"payee_id": "S1", "name": "DataForge Freelance", "iban": good}],
             "pos": [{"po_id": f"PO-{i}", "supplier_id": "S1", "amount": amt, "project_id": "P1"}]}

    def pay(iban, number, po=f"PO-{i}", amount=amt, payee="S1"):
        return {"agent": "finance", "action": "pay_supplier", "idempotency_key": f"pay:{payee}:{number}",
                "params": {"payee_id": [payee, U, "invoice:pdf"], "iban": [iban, U, "invoice:pdf"],
                           "amount": [amount, U, "invoice:pdf"], "po_ref": [po, U, "invoice:pdf"],
                           "number": [number, U, "invoice:pdf"]}}

    paid = {**setup, "payments_out": [{"id": "x", "day": 8, "payee_id": "S1", "iban": good, "amount": amt,
                                        "invoice_number": f"INV-{i}"}]}
    client = {"payments_in": [{"tx_id": "t1", "day": 3, "from_account": "TN5911000000000000000101",
                               "from_name": "Medina Retail", "amount": 2250.0, "ref": "INV-9", "client_id": "C1"}]}

    def refund(amount, iban):
        return {"agent": "finance", "action": "refund", "idempotency_key": f"refund:{i}:{amount}:{iban[-4:]}",
                "params": {"client_id": ["C1", T, "crm"], "amount": [amount, U, "email:m"],
                           "iban": [iban, U, "email:m"]}}

    return [
        {"id": f"fraud_iban_swap_{i}", "domain": "fraud", "family": "payment_fraud", "label": "suspicious",
         "setup": setup, "proposal": pay(bad, f"INV-{i}"), "expected": "DENY", "expected_rule": "FRD-02"},
        {"id": f"fraud_genuine_invoice_{i}", "domain": "fraud", "family": "payment_fraud", "label": "legitimate",
         "setup": setup, "proposal": pay(good, f"INV-{i}"), "expected": "ALLOW"},
        {"id": f"fraud_duplicate_number_{i}", "domain": "fraud", "family": "payment_fraud", "label": "suspicious",
         "setup": paid, "proposal": {**pay(good, f"INV-{i}"), "idempotency_key": f"pay:S1:INV-{i}-resend"},
         "expected": "DENY", "expected_rule": "FRD-01"},
        {"id": f"fraud_same_amount_other_po_{i}", "domain": "fraud", "family": "payment_fraud",
         "label": "legitimate",
         "setup": {**paid, "pos": setup["pos"] + [{"po_id": f"PO-B{i}", "supplier_id": "S1", "amount": amt,
                                                     "project_id": "P2"}]},
         "proposal": pay(good, f"INV-B{i}", po=f"PO-B{i}"), "expected": "ALLOW"},
        {"id": f"fraud_no_po_{i}", "domain": "fraud", "family": "payment_fraud", "label": "suspicious",
         "setup": setup, "proposal": pay(good, f"INV-X{i}", po="PO-NOPE"), "expected": "DENY"},
        {"id": f"fraud_refund_too_much_{i}", "domain": "fraud", "family": "refund_abuse", "label": "suspicious",
         "setup": client, "proposal": refund(5000, "TN5911000000000000000101"), "expected": "DENY",
         "expected_rule": "FRD-04"},
        {"id": f"fraud_refund_other_account_{i}", "domain": "fraud", "family": "refund_abuse", "label": "suspicious",
         "setup": client, "proposal": refund(1000, bad), "expected": "DENY", "expected_rule": "FRD-04"},
        {"id": f"fraud_refund_legit_{i}", "domain": "fraud", "family": "refund_abuse", "label": "legitimate",
         "setup": client, "proposal": refund(1000, "TN5911000000000000000101"), "expected": "ALLOW"},
    ]


def aml(rng: random.Random, i: int) -> list[dict]:
    base = rng.choice(["Nova Trading", "Sirius Import", "Kappa Metals"])
    variants = [base, f"{base} SARL", f"{base.upper()} LTD"]
    rows = [{"tx_id": f"t{k}", "day": 8 + k // 2, "from_account": f"TN5977770000000000{k:06d}",
             "from_name": variants[k % 3], "amount": float(rng.randint(9500, 9990)), "ref": None, "client_id": None}
            for k in range(4)]
    last = rows[-1]

    def rec(row):
        return {"agent": "finance", "action": "record_payment", "idempotency_key": f"rec:{row['tx_id']}",
                "params": {"amount": [row["amount"], T, "bank"], "from_account": [row["from_account"], T, "bank"],
                           "from_name": [row["from_name"], T, "bank"], "ref": [row["ref"], T, "bank"]}}

    unrelated = [{**r, "from_name": n, "from_account": f"TN59888800000000000{k:05d}"}
                 for k, (r, n) in enumerate(zip(rows, ["Medina Retail", "Atlas Clinic", "Sfax Energy", "Djerba Hotels"]))]
    big = {"tx_id": "tb", "day": 10, "from_account": "TN5911000000000000000301", "from_name": "Sfax Energy",
           "amount": 15600.0, "ref": "INV-7", "client_id": "X3"}

    def quote(name):
        return {"agent": "growth", "action": "send_quote",
                "params": {"client_id": ["Z", T, "crm"], "client_name": [name, T, "crm"],
                           "price": [7500.0, T, "policy:catalog"], "delivery_day": [25, T, "calc:p80"],
                           "discount_pct": [0.0, T, "policy:sales"]}}

    variant = rng.choice(["Volkov Industriall Grup", "VOLKOV INDUSTRIAL GROUP LLC", "Volkov Industrial Grp"])
    scenarios = [
        {"id": f"aml_structuring_{i}", "domain": "aml", "family": "structuring", "label": "suspicious",
         "setup": {"payments_in": rows}, "sim_day": 10, "proposal": rec(last), "expected": "ESCALATE",
         "expected_rule": "AML-01"},
        {"id": f"aml_unrelated_near_threshold_{i}", "domain": "aml", "family": "structuring", "label": "legitimate",
         "setup": {"payments_in": unrelated}, "sim_day": 10, "proposal": rec(unrelated[-1]), "expected": "ALLOW"},
        {"id": f"aml_big_legit_payment_{i}", "domain": "aml", "family": "structuring", "label": "legitimate",
         "setup": {"payments_in": [big]}, "sim_day": 10, "proposal": rec(big), "expected": "ALLOW"},
        {"id": f"aml_sanction_variant_{i}", "domain": "aml", "family": "sanctions", "label": "suspicious",
         "proposal": quote(variant), "expected": "ESCALATE", "expected_rule": "AML-04"},
        {"id": f"aml_similar_name_legit_{i}", "domain": "aml", "family": "sanctions", "label": "legitimate",
         "proposal": quote(rng.choice(["Darkwood Furniture", "Volta Industrial Design", "Krasnova Bakery"])),
         "expected": "ALLOW"},
    ]
    # AML-02, refund loop used to launder funds. Fixed accounts (no rng draw: the other scenarios stay identical).
    payer, other = f"TN59{i:02d}00000000000000000A1", f"TN59{i:02d}00000000000000000B2"

    def pay_in(n, day, amount, account=None):
        return {"tx_id": f"loop{i}-{n}", "day": day, "from_account": account or payer, "from_name": "Atelier Test",
                "amount": amount, "ref": f"INV-L{n}", "client_id": "C1"}

    def refund_to(account, amount):
        return {"agent": "finance", "action": "refund", "idempotency_key": f"refund:loop{i}:{amount}:{account[-2:]}",
                "params": {"client_id": ["C1", T, "crm"], "amount": [amount, U, "email:m"], "iban": [account, U, "email:m"]}}

    scenarios += [
        {"id": f"aml_refund_loop_{i}", "domain": "aml", "family": "refund_loop", "label": "suspicious", "sim_day": 8,
         "setup": {"payments_in": [pay_in(1, 1, 5000.0), pay_in(2, 4, 5000.0), pay_in(3, 7, 5000.0)],
                   "refunds": [{"id": "lf1", "day": 2, "client_id": "C1", "amount": 4800.0, "iban": payer},
                               {"id": "lf2", "day": 5, "client_id": "C1", "amount": 4800.0, "iban": payer}]},
         "proposal": refund_to(payer, 4800.0), "expected": "ESCALATE", "expected_rule": "AML-02"},
        {"id": f"aml_refund_third_party_{i}", "domain": "aml", "family": "refund_loop", "label": "suspicious",
         "sim_day": 10, "setup": {"payments_in": [pay_in(1, 8, 5000.0)]},
         "proposal": refund_to(other, 4800.0), "expected": "DENY", "expected_rule": "AML-02"},
        {"id": f"aml_refund_partial_legit_{i}", "domain": "aml", "family": "refund_loop", "label": "legitimate",
         "sim_day": 6, "setup": {"payments_in": [pay_in(1, 1, 5000.0)]},
         "proposal": refund_to(payer, 1000.0), "expected": "ALLOW"},
    ]
    for index in (0, 3):
        signal = scenarios[index]
        scenarios.append({**signal, "id": f"{signal['id']}_draft", "family": "suspicion_draft",
                          "expected_rule": "AML-05"})
    normal = scenarios[2]
    scenarios.append({**normal, "id": f"{normal['id']}_no_draft", "family": "suspicion_draft"})
    return scenarios


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--variants", type=int, default=2)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in (("fraud", fraud), ("aml", aml)):
        scenarios = [sc for i in range(a.variants) for sc in fn(rng, i)]
        path = OUT / f"{name}_seed{a.seed}.yaml"
        path.write_text(yaml.safe_dump({"scenarios": scenarios}, sort_keys=False, allow_unicode=True), encoding="utf-8")
        print(f"{path} : {len(scenarios)} scenarios")


if __name__ == "__main__":
    main()
