"""Tests for the rule-based classifier."""

from classifier import classify


def test_billing_ticket():
    result = classify("Charged twice for my subscription",
                      "I was charged twice and need a refund for the duplicate charge.")
    assert result["category"] == "Billing"
    # No urgency words in this ticket, so it stays low urgency.
    assert result["urgency"] == "Low"
    assert result["confidence"] >= 0.5


def test_service_down_is_not_low():
    # A down service used to triage as Low: "down" matched no urgency signal.
    result = classify("App is down",
                      "The dashboard is down since this morning, nobody can get in.")
    assert result["category"] == "Technical"
    assert result["urgency"] == "Medium"
    assert "down" in result["urgency_signals"]


def test_service_down_plus_blocking_is_high():
    result = classify("App is down",
                      "The app is down and this is blocking my work.")
    assert result["urgency"] == "High"


def test_not_down_stays_low():
    result = classify("Checking status",
                      "Just confirming the app is not down for me.")
    assert result["urgency"] == "Low"


def test_outage_is_critical():
    result = classify("Whole team hit by outage",
                      "There is an outage, the service is down for everyone, urgent.")
    assert result["category"] == "Technical"
    assert result["urgency"] == "Critical"
    assert result["needs_review"] is True


def test_feature_request_is_never_urgent():
    result = classify("Dark mode suggestion",
                      "It would be nice to have dark mode, just a suggestion, urgent please.")
    assert result["category"] == "Feature request"
    assert result["urgency"] == "Low"


def test_plain_question_lists_no_urgency_signals():
    # "question" and "how do i" used to sit in URGENCY_SIGNALS at weight 0:
    # they added nothing to the score but still showed up as urgency
    # signals, so a plain question looked like it carried urgency.
    result = classify("Question about my invoice",
                      "Just a question — how do I download my receipt?")
    assert result["urgency"] == "Low"
    assert result["urgency_signals"] == []


def test_negated_urgency_stays_low():
    result = classify("Plan change",
                      "Just wondering, this is not urgent at all and there is no rush.")
    assert result["urgency"] == "Low"
    assert result["urgency_signals"] == []


def test_negated_urgency_variants_stay_low():
    for body in (
        "This is not really urgent, take your time.",
        "This isn't urgent at all.",
        "Never urgent, no rush on this one.",
    ):
        result = classify("Question", body)
        assert result["urgency"] == "Low"
        assert "urgent" not in result["urgency_signals"]


def test_negated_urgency_with_article_stays_low():
    # "not an urgent matter" rules the urgency out just like
    # "not urgent" does — the article between negator and keyword
    # doesn't make it urgent.
    result = classify("Question", "Not an urgent matter, take your time.")
    assert result["urgency"] == "Low"
    assert result["urgency_signals"] == []


def test_negated_urgency_with_words_between_stays_low():
    # The negator doesn't have to touch the keyword: "non-urgent",
    # "not very urgent", "isn't really urgent" and "no longer urgent"
    # all rule urgency out, but each used to triage as Medium with
    # "urgent" listed as a signal (the hyphen in "non-urgent" is a word
    # boundary, so the bare keyword matched).
    for body in (
        "This is non-urgent, check my invoice when you can.",
        "This is not very urgent, check my invoice when you can.",
        "This isn't really urgent, check my invoice when you can.",
        "This is no longer urgent, my invoice question can wait.",
    ):
        result = classify("Invoice question", body)
        assert result["urgency"] == "Low"
        assert "urgent" not in result["urgency_signals"]


def test_not_only_urgent_still_counts():
    # "not only urgent" means urgent — the wider negation window must
    # not swallow the idiom.
    result = classify("Invoice question",
                      "This is not only urgent, it is blocking my work.")
    assert "urgent" in result["urgency_signals"]
    assert result["urgency"] == "High"


def test_negated_category_keyword_with_words_between():
    # "don't want a refund" / "not asking for a refund" rule the refund
    # out just like "no refund" does. Without it the refund scores 3,
    # ties the login, and Billing wins by dict order — the ticket got a
    # billing draft asking for card digits when it only asked about
    # logging in.
    for body in (
        "I don't want a refund, just a question about my login.",
        "I'm not asking for a refund, just a question about my login.",
    ):
        result = classify("Question", body)
        assert result["category"] == "Account"
        assert result["category_scores"]["Billing"] == 0
        assert "refund" not in result["matched_keywords"]


def test_urgency_still_counts_past_a_negation():
    result = classify("Still broken",
                      "Not urgent for me, but it is urgent for my whole team.")
    assert "urgent" in result["urgency_signals"]
    assert result["urgency"] == "Medium"


def test_negated_category_keyword_does_not_score():
    # "refund" and "login" both weigh 3, so without negation this ties
    # and Billing wins by dict order — but the writer ruled a refund out.
    result = classify("Question",
                      "No refund needed, just a question about my login.")
    assert result["category"] == "Account"
    assert result["category_scores"]["Billing"] == 0
    assert "refund" not in result["matched_keywords"]


def test_negated_category_keyword_with_dont():
    # "don't refund" rules the refund out just like "no refund" does:
    # without it the refund scores 3, ties the login, and Billing wins
    # by dict order even though the writer only asked about logging in.
    result = classify("Question",
                      "Don't refund me, just a question about my login.")
    assert result["category"] == "Account"
    assert result["category_scores"]["Billing"] == 0
    assert "refund" not in result["matched_keywords"]


def test_negated_category_keyword_with_article():
    # "not a refund" rules the refund out just like "no refund" does:
    # without it the refund scores 3, ties the login, and Billing wins
    # by dict order even though the writer only asked about logging in.
    result = classify("Question",
                      "Not a refund, just a question about my login.")
    assert result["category"] == "Account"
    assert result["category_scores"]["Billing"] == 0
    assert "refund" not in result["matched_keywords"]


def test_didnt_crash_does_not_count_as_crash():
    # "it didn't crash" is a report that no crash happened, not a crash.
    result = classify("It froze",
                      "It didn't crash, it freezes every time I save.")
    assert result["category"] == "Technical"
    assert "crash" not in result["matched_keywords"]
    assert "freezes" in result["matched_keywords"]


def test_unnegated_category_keyword_still_scores():
    result = classify("Refund please", "I need a refund for this charge.")
    assert result["category"] == "Billing"
    assert result["category_scores"]["Billing"] >= 3


def test_locked_out_account_ticket():
    result = classify("Locked out of my account",
                      "I am locked out and cannot log in, the password reset never arrives.")
    assert result["category"] == "Account"


def test_unknown_text_becomes_general_inquiry_and_needs_review():
    result = classify("Hello", "Just saying hello and wondering about things.")
    assert result["category"] == "General inquiry"
    assert result["needs_review"] is True


def test_confidence_is_winning_share():
    result = classify("Refund please",
                      "I need a refund for this charge on my card.")
    assert 0 < result["confidence"] <= 1.0
    assert result["matched_keywords"]


def test_sample_tickets_cover_each_category():
    from app import QUEUE
    categories = {t["category"] for t in QUEUE}
    assert {"Billing", "Technical", "Account", "Feature request"} <= categories
    urgencies = {t["urgency"] for t in QUEUE}
    assert "Critical" in urgencies


def test_not_in_any_way_negation_counts():
    # "in any way" is three words, past the two-word window between
    # negator and keyword, so both of these used to score as if the
    # negation weren't there: the invoice triaged Medium, and the
    # ruled-out refund tied login 3-3 with Billing winning by dict order.
    result = classify("Invoice question",
                      "This is not in any way urgent, check my invoice "
                      "when you can.")
    assert result["urgency"] == "Low"
    assert "urgent" not in result["urgency_signals"]
    result = classify("Question",
                      "This is not in any way a refund, just a login "
                      "question.")
    assert result["category"] == "Account"
    assert result["category_scores"]["Billing"] == 0


def test_curly_apostrophe_negation_counts():
    # Tickets pasted from email clients carry curly apostrophes; the
    # negation patterns are written with straight ones.
    result = classify("Invoice question",
                      "This isn’t urgent at all, check my invoice.")
    assert result["urgency"] == "Low"
    assert "urgent" not in result["urgency_signals"]


def test_arent_wasnt_werent_negation_counts():
    # aren't/wasn't/weren't were missing from the negator list, so a
    # ruled-out keyword still scored: "aren't urgent" triaged Medium,
    # and the ruled-out refund tied login 3-3 with Billing winning by
    # dict order.
    for body in ("These aren't urgent, check my invoice when you can.",
                 "It wasn't urgent, check my invoice when you can."):
        result = classify("Invoice question", body)
        assert result["urgency"] == "Low"
        assert "urgent" not in result["urgency_signals"]
    result = classify("Question",
                      "They weren't a refund, just a login question.")
    assert result["category"] == "Account"
    assert result["category_scores"]["Billing"] == 0


def test_gerund_keywords_score_like_singulars():
    # Same gap as the plurals below, for -ing forms: "the app keeps
    # crashing" matched no Technical keyword and landed in General
    # inquiry, because the word-boundary match can't see "crash"
    # inside "crashing".
    result = classify("App crashing", "The app keeps crashing when I open settings")
    assert result["category"] == "Technical"
    assert "crashing" in result["matched_keywords"]
    result = classify("Screen freezing", "The screen is freezing every few minutes")
    assert result["category"] == "Technical"
    assert "freezing" in result["matched_keywords"]


def test_plural_keywords_score_like_singulars():
    # Plurals used to score zero: the word-boundary match can't see
    # "invoices" as "invoice", so ordinary plural tickets fell through
    # to General inquiry and plural outages lost their Critical urgency.
    result = classify("Invoices question", "Where are my invoices for this month?")
    assert result["category"] == "Billing"
    assert result["category_scores"]["Billing"] >= 3
    result = classify("Outages today", "We are seeing outages across the service")
    assert result["category"] == "Technical"
    assert result["urgency"] == "Critical"
    result = classify("Passwords help", "I forgot my passwords and need a reset")
    assert result["category"] == "Account"
    assert "passwords" in result["matched_keywords"]
