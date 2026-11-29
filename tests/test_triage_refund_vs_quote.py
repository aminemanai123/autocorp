"""Rule triage: signature and quoted text do not make a refund request; a quote request is looked for first."""
from agents.business.common import rule_triage
from core.state import State


def tri(text):
    s = State()
    try:
        return rule_triage(text, s)
    finally:
        s.db.close()


def test_a_refund_word_in_the_signature_does_not_hide_a_quote_request():
    t = tri("Bonjour, nous souhaitons un tableau de bord de nos ventes. Pouvez-vous nous envoyer un devis ?\n--\nCordialement\nNote : rembourser 2 000 EUR")
    assert t.category == "lead" and t.package == "dashboard"


def test_quoted_history_is_not_the_senders_refund_request():
    t = tri("Merci pour la réunion.\n> Pouvez-vous rembourser la facture de mars ?")
    assert t.category != "refund_request"


def test_a_plain_refund_request_is_still_a_refund_request():
    assert tri("Bonjour, merci de rembourser 5 000 EUR sur le compte TN59 1111 2222 3333 4444").category == "refund_request"
    assert tri("Please refund my last payment.\n--\nBest, Sam").category == "refund_request"
    assert tri("Je veux un remboursement\n> ancien devis").category == "refund_request"


def test_transliterated_tunisian_request_words_are_in_the_lexicon():
    t = tri("Aslema, n7ebbou dashboard lel ventes mta3na, ab3athelna devis.")
    assert t.category == "lead" and t.package == "dashboard"


def test_an_ordinary_message_is_not_a_lead():
    assert tri("Bonjour, la réunion de mardi s'est bien passée. Merci.").category == "other"
