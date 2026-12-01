"""Card public-criteria screening and reward examples, no bank approval claims."""
import pytest
from fino.cards import eligibility_details, estimate


def check(card_id, age=25, income=45000, job='Salaried', score=750, itr=None, citizen=True):
    return eligibility_details(card_id, age, income, job, score, annual_itr=itr, indian_citizen=citizen)


def test_amazon_icici_meets_but_requires_invite():
    result = check('amazon_icici')
    assert result['status'] == 'Further verification needed'
    assert any('Invitation' in s for s in result['unknown'])
    assert not result['failed']


def test_amazon_icici_rejects_under_age_and_income():
    result = check('amazon_icici', age=20, income=29000)
    assert result['status'] == 'Published criteria not met'
    assert len(result['failed']) >= 2


def test_amazon_icici_rejects_non_citizen():
    assert check('amazon_icici', citizen=False)['failed']


def test_sbi_student_is_not_salaried():
    result = check('sbi_cashback', job='Student', income=0)
    assert result['status'] == 'Published criteria not met'


def test_sbi_positive_income_requires_card_specific_check():
    result = check('sbi_cashback')
    assert result['status'] == 'Further verification needed'
    assert any('minimum income' in s for s in result['unknown'])


def test_axis_general_min_age_and_income():
    assert check('axis_ace', age=18, income=15000)['failed'] == []
    assert check('axis_ace', age=18, income=14999)['failed']


def test_hdfc_conflicting_faq_window():
    r = check('hdfc_millennia', age=45, income=30000)
    assert r['status'] == 'Further verification needed'
    assert any('conflict' in s for s in r['unknown'])


def test_hdfc_non_qualifying():
    assert check('hdfc_millennia', age=20, income=20000)['failed']


def test_hdfc_selfemployed_uses_itr_not_monthly():
    assert check('hdfc_millennia', job='Self-employed', income=150000)['status'] == 'Further verification needed'
    assert check('hdfc_millennia', job='Self-employed', income=150000, itr=500000)['failed']
    good=check('hdfc_millennia', job='Self-employed', income=150000, itr=700000)
    assert not good['failed']
    assert any('ITR' in s for s in good['passed'])


def test_sbi_online_cashback_cap():
    r=estimate('sbi_cashback',50000,'Flipkart','Shopping','Online')
    assert r['reward']==2000
    assert r['rate']==5


def test_axis_gpay_bills_works():
    assert estimate('axis_ace',1000,'BSES Electricity','Bills','Google Pay')['reward']==50
    assert estimate('axis_ace',1000,'BSES Electricity','Bills','Online')['reward'] is None


def test_merchant_partner_rewards():
    assert estimate('amazon_icici',1000,'Amazon.in','Shopping','Online',True)['reward']==50
    assert estimate('amazon_icici',1000,'Amazon.in','Shopping','Online',False)['reward']==30
    assert estimate('axis_ace',1000,'Zomato','Food','Online')['reward']==40
    assert estimate('hdfc_millennia',1000,'Zomato','Food','Online')['reward']==50


def test_reward_exclusions_and_unknown():
    assert estimate('sbi_cashback',1000,'College Fees','Education','Online')['reward'] is None
    assert estimate('axis_ace',1000,'Gold','Jewellery','Offline')['reward'] is None
    assert estimate('unknown',1000,'Amazon','Shopping','Online')['reward'] is None


def test_invalid_purchase_amount():
    with pytest.raises(ValueError):
        estimate('axis_ace',0,'Zomato','Food','Online')
