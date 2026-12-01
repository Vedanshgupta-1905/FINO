"""FINO v2 card catalog sync, for manual runs or Windows Task Scheduler.

Online: python scripts/sync_card_catalog.py --online
Offline: python scripts/sync_card_catalog.py --cards "C:\\...\\cards.csv" --changes "C:\\...\\changes.csv"
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fino.card_catalog_v2 import import_csv_pair, sync_online
from fino import database as db


def main():
    parser = argparse.ArgumentParser(description='Sync India Card Catalog open data into FINO MySQL')
    parser.add_argument('--online', action='store_true', help='Fetch official m16s open-data CSV URLs now')
    parser.add_argument('--cards', type=Path, help='Local cards.csv (offline import)')
    parser.add_argument('--changes', type=Path, help='Local changes.csv (optional)')
    args = parser.parse_args()
    if not args.online and not args.cards:
        parser.error('Choose --online or --cards PATH')
    if args.online and args.cards:
        parser.error('Choose only one input method')
    try:
        db.initialize()
        if args.online:
            result = sync_online()
        else:
            if not args.cards.is_file():
                parser.error(f'Card CSV not found: {args.cards}')
            changes = args.changes.read_bytes() if args.changes else None
            result = import_csv_pair(args.cards.read_bytes(), changes,
                                     source_label='m16s.in (offline download)')
        print(f"FINO V2 catalog synced: {result['total']} cards; {result['new']} new; "
              f"{result['changed']} updated; {result['unchanged']} unchanged. "
              f"Change log entries in source: {result['changes']}.")
    except Exception as exc:
        print(f'FINO V2 sync failed (existing catalog retained): {exc}', file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
