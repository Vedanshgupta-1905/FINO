"""Two opt-in V2 Streamlit views; the original 8-card reward engine is unaffected."""
from __future__ import annotations
import json
from datetime import date, datetime
import math
import streamlit as st
import pandas as pd
from fino import card_catalog_v2 as catalog
from fino import database as db


def _ready():
    """Do not delete / change original manual expense or owned card tables."""
    try:
        con = db.connect()
        try:
            catalog.ensure_tables(con)
        finally:
            con.close()
        return True
    except Exception as exc:
        st.error(f'Local MySQL is unavailable: {exc}')
        st.info('Start MySQL and check .env. The original FINO features will continue to work.')
        return False


def _sync_button(prefix: str):
    left, right = st.columns([1, 2])
    with left:
        if st.button('🔄 Sync catalog + changes', key=prefix+'_sync', type='primary', use_container_width=True):
            try:
                with st.spinner('Fetching the public card dataset and change history...'):
                    result = catalog.sync_online()
                st.session_state['v2_last_sync_note'] = (f"Imported {result['total']} cards. New: {result['new']}; changed: {result['changed']}; unchanged: {result['unchanged']}.")
                st.rerun()
            except Exception as exc:
                st.error(f'Online sync failed: {exc}')
                st.caption('Existing records were not intentionally deleted. You can import downloaded CSVs below.')
    with right:
        st.caption('This is a **manual** refresh. Daily auto-refresh requires the included Windows scheduler script and Task Scheduler setup.')
    with st.expander('No internet in FINO? Import downloaded dataset files', expanded=False):
        st.markdown('Download **cards.csv** and **changes.csv** from [India Card Catalog open data](https://m16s.in/data/), then import them here. No credit-card account numbers are needed.')
        c = st.file_uploader('cards.csv (required)', type=['csv'], key=prefix+'_cards_file')
        h = st.file_uploader('changes.csv (optional)', type=['csv'], key=prefix+'_changes_file')
        if st.button('Import CSV files to MySQL', key=prefix+'_import', disabled=c is None):
            try:
                result = catalog.import_csv_pair(c.getvalue(),h.getvalue() if h is not None else None,
                                                  source_label='m16s.in (manual import)')
                st.session_state['v2_last_sync_note'] = (f"Imported {result['total']} cards and {result['changes']} change entries.")
                st.rerun()
            except Exception as exc:
                st.error(f'Import could not finish: {exc}')


def _fee(amount):
    return 'Not published / missing' if amount is None else f'₹{float(amount):,.0f}'


def _source_links(card):
    sources = [('Issuer card page',card.get('issuer_url')),
               ('Official terms / MITC', card.get('terms_url')),
               ('Catalog record',card.get('catalog_url'))]
    cols = st.columns(3)
    for col,(title,url) in zip(cols,sources):
        with col:
            if url and url.startswith(('https://','http://')):
                st.link_button(title,url,use_container_width=True)


def _detail(card):
    st.markdown(f"#### {card['card_name']}")
    st.caption(f"{card['issuer']}  ·  Catalog status: {card['availability'] or 'not stated'}  ·  "
               f"Data source: {card['source_quality'] or 'unspecified'}  ·  "
               f"Issuer documents read: {card['date_read'] or 'date not provided'}")
    cc=st.columns(3)
    cc[0].metric('Joining fee',_fee(card.get('joining_fee')))
    cc[1].metric('Annual fee',_fee(card.get('annual_fee')))
    cc[2].metric('Fee waiver spend',_fee(card.get('waiver_spend')))
    rate = card.get('base_return_pct')
    st.markdown('**Published basic reward details**')
    st.write(f"Reward currency: {card.get('reward_currency') or 'not published'}. "
             f"Base return: {rate}%" if rate is not None else
             f"Reward currency: {card.get('reward_currency') or 'not published'}. Base return: not published.")
    for field, label in [
        ('base_earn','Base earning rules'),('accelerated_earn','Accelerated rewards'),
        ('reward_caps','Caps and limits'),('reward_exclusions','Exclusions'),
        ('eligibility','Published eligibility'),('reward_notes','Other notes'),
    ]:
        with st.expander(label, expanded=field in ('reward_caps','reward_exclusions')):
            st.write(card.get(field) or 'Not stated in the available source.')
    fields = {}
    try:
        fields = json.loads(card.get('field_status_json') or '{}')
    except (ValueError,TypeError):
        pass
    if fields:
        st.caption('Source verification by field: ' + ', '.join(
            f'{key.replace("_", " ")}: {status}' for key,status in fields.items()))
    if card.get('unverified_fields'):
        st.warning('Source marks these fields unverified: '+card['unverified_fields'][:1300])
    _source_links(card)
    st.caption('FINO is displaying the public dataset, not independently verifying today’s bank offer. Details can change; confirm with the issuing bank. Additional cards are **catalog-only** until their reward rules are implemented and tested.')


def render_catalog_tab():
    st.subheader('🌏 Indian Credit Card Catalog — Version 2')
    st.write('Explore a much larger list of real Indian cards in local MySQL. Search by bank, card, fees and rewards. The original **8 detailed reward calculators** are preserved in the Reward Checker tab.')
    st.caption('Data: India Card Catalog, m16s.in (Saurabh Garg), CC BY 4.0. FINO adapts fields for a local searchable database; no card images/logos are bundled.')
    if not _ready():
        return
    if st.session_state.get('v2_last_sync_note'):
        st.success(st.session_state.pop('v2_last_sync_note'))
    try:
        info = catalog.catalog_summary()
    except Exception as exc:
        st.error(f'Catalog unavailable: {exc}')
        return
    a,b,c=st.columns(3)
    a.metric('Catalog cards',info['total'])
    b.metric('Issuers',info['issuers'])
    sync=info['sync'] or {}
    c.metric('Last local sync',str(sync.get('synced_at','Not synced'))[:16])
    _sync_button('v2_catalog')
    if not info['total']:
        st.info('No external cards imported yet. Click **Sync catalog + changes** (internet required), or download CSV files and import manually. Existing 8-card Advisor remains available.')
        return
    st.markdown('#### Find a card')
    try:
        bank_list=['All issuers']+catalog.issuers()
        a,b,c=st.columns([2,1,1])
        with a: query=st.text_input('Card / bank / type',placeholder='Search HDFC, SBI, travel, cashback...',key='v2_find')
        with b: bank=st.selectbox('Issuer',bank_list,key='v2_bank')
        with c: status=st.selectbox('Availability',['All','open','invite-only','closed-to-new'],key='v2_status')
        d,e=st.columns([1,3])
        with d: quality=st.selectbox('Source quality',['All','primary','mixed','aggregator'],key='v2_quality')
        frame=catalog.search_cards(query,bank if bank!='All issuers' else '',
                                   status if status!='All' else '',
                                   quality if quality!='All' else '',page=1,page_size=15)
        st.caption(f"{frame['total']} matching cards · Source has field-level issuer/unverified flags; unknown fees are not treated as free.")
        page=st.selectbox('Results page',list(range(1,frame['pages']+1)),key='v2_page')
        if page!=1:
            frame=catalog.search_cards(query,bank if bank!='All issuers' else '',
                                       status if status!='All' else '',
                                       quality if quality!='All' else '',page=page,page_size=15)
        rows=frame['rows']
        if rows:
            df=pd.DataFrame([{
                'Bank':r['issuer'],'Card':r['card_name'],
                'Availability':r['availability'] or 'Unknown',
                'Annual fee':_fee(r['annual_fee']),
                'Joining fee':_fee(r['joining_fee']),
                'Base rate': f"{r['base_return_pct']}%" if r['base_return_pct'] is not None else 'Not stated',
                'Quality':r['source_quality'],
                'Read on':str(r['date_read'] or 'Not provided'),
            } for r in rows])
            st.dataframe(df,hide_index=True,use_container_width=True)
            selected=st.selectbox('Full details for',range(len(rows)),
                                  format_func=lambda i:f"{rows[i]['issuer']} — {rows[i]['card_name']}",key='v2_selected_card')
            detail=catalog.card_detail(rows[selected]['card_key'])
            if detail: _detail(detail)
        else:
            st.info('No cards match those filters.')
    except Exception as exc:
        st.error(f'Could not load cards from local MySQL: {exc}')
    with st.expander('⚖️ Compare any 2–4 catalog cards', expanded=False):
        st.caption('Compare published fees and reward descriptions side by side. This is NOT a precise transaction-level cashback calculator.')
        try:
            options=catalog.card_options()
            labels={r['card_key']:f"{r['issuer']} — {r['card_name']}" for r in options}
            selection=st.multiselect('Pick cards for comparison',list(labels),
                                     format_func=lambda k:labels[k],max_selections=4,key='v2_compare_select')
            if len(selection)>=2:
                records=[catalog.card_detail(k) for k in selection]
                summary=[]
                for record in records:
                    if record is None: continue
                    summary.append({
                        'Card':record['card_name'],'Bank':record['issuer'],
                        'Annual fee':_fee(record['annual_fee']),
                        'Fee waiver spend':_fee(record['waiver_spend']),
                        'Base return':str(record['base_return_pct'])+'%' if record['base_return_pct'] is not None else 'Unknown',
                        'Accelerated rewards':(record.get('accelerated_earn') or 'Not published')[:300],
                        'Reward caps':(record.get('reward_caps') or 'Not published')[:300],
                        'Exclusions':(record.get('reward_exclusions') or 'Not published')[:300],
                        'Source quality':record['source_quality'],
                        'Documents read':str(record['date_read'] or 'Not provided'),
                    })
                st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
            elif selection:
                st.info('Select at least two cards.')
        except Exception as exc:
            st.error(f'Comparison unavailable: {exc}')


def render_changes_tab():
    st.subheader('🗓️ Reward and Fee Change Tracker')
    st.write('Browse **dated changes**: new or revised rewards, fees, exclusions and lounge benefits. This is a public change feed and does not automatically amend the eight-card reward calculation rules.')
    st.caption('Data and attribution: India Card Catalog, m16s.in/data/, CC BY 4.0; actual issuer effective dates and terms should be checked before making a decision.')
    if not _ready():
        return
    if st.session_state.get('v2_last_sync_note'):
        st.success(st.session_state.pop('v2_last_sync_note'))
    _sync_button('v2_changes')
    query=st.text_input('Search issuer or changes',key='v2_change_find',placeholder='e.g. cashback, Axis, lounge...')
    try:
        changes=catalog.recent_changes(search=query,limit=100)
    except Exception as exc:
        st.error(f'Change history unavailable: {exc}')
        return
    if not changes:
        st.info('No change records found yet. Sync the latest CSV files under All Indian Cards first.')
        return
    now=date.today()
    upcoming=sum(1 for c in changes if c['effective'] and str(c['effective'])[:10]>str(now))
    a,b=st.columns(2)
    a.metric('Recent change rows shown',len(changes))
    b.metric('Upcoming effective dates shown',upcoming)
    for item in changes:
        when=str(item.get('effective') or item.get('announced') or 'Date not supplied')[:10]
        title=f"{when} · {item.get('issuer') or 'Issuer not stated'} · {item.get('title') or 'Update'}"
        with st.expander(title):
            st.write(item.get('summary') or 'The dataset does not provide a detailed summary.')
            st.caption(f"Card: {item.get('card_name') or 'Bank-wide change'} · Type: {item.get('change_type') or 'Unspecified'} · Area: {item.get('area') or 'Unspecified'}")
            if item.get('source_url'):
                st.link_button('Read original source',item['source_url'])
            if item.get('effective') and str(item['effective'])[:10]>str(now):
                st.info('This change is scheduled for a future date in the source data.')
    st.caption('No automatic change detection occurs when the app is closed unless the Windows scheduled sync is configured and the PC is running.')
