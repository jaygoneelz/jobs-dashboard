import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers' / 'transferable'))
import update as TR

CSV = '﻿Organisation Name,Town/City,County,Type & Rating,Route\n' \
      'Reach plc,London,,Worker (A rating),Skilled Worker\n' \
      'Reach plc,London,,Worker (A rating),Scale-up\n' \
      'Acme Care Ltd,Leeds,West Yorkshire,Worker (A rating),Skilled Worker\n' \
      'Seasonal Farm Co,Hereford,,Temporary Worker (A rating),Seasonal Worker\n' \
      'Zed Media,,,Worker (B rating),Skilled Worker\n'


def test_register_rows_keeps_worker_routes_and_merges_them():
    rows = TR.register_rows(CSV)
    assert rows == [
        ['Acme Care Ltd', 'Leeds', 'S', 'A'],
        ['Reach plc', 'London', 'SU', 'A'],
        ['Zed Media', '', 'S', 'B'],
    ]
