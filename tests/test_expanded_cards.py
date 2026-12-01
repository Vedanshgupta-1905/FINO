import pytest
from fino.cards import CARDS, CARD_INFO, eligibility_details, estimate, reward_details


def test_eight_real_cards_unique_sources():
    assert len(CARDS) == 8
    assert len({c.id for c in CARDS}) == len(CARDS)
    assert all(c.id in CARD_INFO and c.url.startswith('https://') for c in CARDS)


def test_flipkart_cashback_and_quarterly_cap():
    r = reward_details('flipkart_axis', 100000, 'Myntra', 'Shopping', 'Online', bucket_used=500)
    assert r['rate'] == 7.5 and r['reward'] == 3500
    assert r['cap'] == 4000 and r['period'] == 'Statement quarter'
    assert estimate('flipkart_axis',1000,'Utility Bill','Bills','Online')['reward'] is None


def test_swiggy_rewards_and_mcc():
    r = reward_details('swiggy_hdfc',5000,'Swiggy','Food','Swiggy App',bucket_used=1400)
    assert r['reward'] == 100 and r['rate'] == 10
    assert estimate('swiggy_hdfc',1000,'Myntra','Shopping','Online')['reward'] is None
    m = reward_details('swiggy_hdfc',3000,'Myntra','Shopping','Online',mcc='5651')
    assert m['reward'] == 150 and m['rate'] == 5
    assert reward_details('swiggy_hdfc',3000,'Myntra','Shopping','Online',mcc='0000')['reward'] is None


def test_hsbc_new_rate_and_cap():
    r = reward_details('hsbc_live_plus',20000,'Zomato','Food','Online',bucket_used=700)
    assert r['rate'] == 10 and r['cap'] == 1200 and r['reward'] == 500
    assert estimate('hsbc_live_plus',1000,'Fuel station','Fuel','Offline')['reward'] is None


def test_airtel_axis_dynamic_caps():
    assert estimate('airtel_axis',1000,'Airtel','Bills','Airtel Thanks')['reward'] is None
    r = reward_details('airtel_axis',1000,'Airtel','Bills','Airtel Thanks',airtel_base_cashback=50)
    assert r['rate']==25 and r['cap']==100 and r['reward']==100
    r2 = reward_details('airtel_axis',1000,'Airtel','Bills','Airtel Thanks',airtel_base_cashback=50,bucket_used=75)
    assert r2['reward']==25
    w=reward_details('airtel_axis',2000,'Blinkit','Food','Online',bucket_used=150)
    assert w['reward']==50 and 'wallet' in w['reward_kind'].lower()
    assert estimate('airtel_axis',300,'Blinkit','Food','Online')['reward'] is None


def test_hsbc_public_income_and_age():
    result=eligibility_details('hsbc_live_plus',24,55000,'Salaried')
    assert not result['failed']
    assert result['unknown']
    assert eligibility_details('hsbc_live_plus',24,40000,'Salaried')['failed']
    assert eligibility_details('hsbc_live_plus',24,100000,'Self-employed')['failed']


def test_axis_cards_public_age_only():
    for card in ['flipkart_axis','airtel_axis']:
        assert eligibility_details(card,17,30000,'Salaried')['failed']
        assert not eligibility_details(card,25,30000,'Salaried')['failed']


def test_invalid_amount_and_empty_merchant():
    with pytest.raises(ValueError): estimate('hsbc_live_plus',0,'Test','Food','Online')
    assert estimate('hsbc_live_plus',1000,'','Food','Online')['reward'] is None
