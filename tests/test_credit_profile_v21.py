"""Regression checks for FINO credit-profile feedback (not approval predictions)."""
from fino.cards import CARDS, credit_profile_assessment, eligibility_details


def test_high_score_is_favourable_but_not_approval():
    strong = credit_profile_assessment(888)
    assert strong['level'] == 'strong'
    assert 'approval' not in strong['label'].lower()


def test_score_changes_on_ui_without_inventing_bank_cutoffs():
    assert credit_profile_assessment(720)['level'] == 'good'
    assert credit_profile_assessment(620)['level'] == 'caution'
    assert credit_profile_assessment(None)['level'] == 'unknown'


def test_hsbc_income_rule_independent_of_score():
    for score in (888, 720, 620):
        result = eligibility_details('hsbc_live_plus', 25, 45000, 'Salaried', score)
        assert result['failed']
        assert '600,000' in result['failed'][0]
    good_income = eligibility_details('hsbc_live_plus', 25, 50000, 'Salaried', 888)
    assert not good_income['failed']


def test_all_eight_cards_offer_score_annotation():
    for card in CARDS:
        result = eligibility_details(card.id, 25, 45000, 'Salaried', 888)
        assert result['credit_profile']['score'] == 888
