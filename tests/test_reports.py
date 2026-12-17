"""Offline checks using KOA's reported key figures (source URLs in SEEDS)."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import reports

samples={
    '2025Q4': """Kongsberg Automotive
Q4 2025 Q4 2024 FY 2025 FY 2024
1 Operating revenues 167.5 185.2 712.8 788.2
3 Operating profit/(loss) (EBIT) 9.4 1.1 13.6 18.7
4 EBIT margin(%) 5.6% 0.6% 1.9% 2.4%
9 Net income 2.8 (13.1) 0.2 (18.2)
10 Cash flow from (used by) operating activities 22.4 13.7 58.5 32.4
13 Free cash flow 11.5 4.2 6.7 (20.3)
17 Net interest-bearing debt 107.9 121.9 107.9 121.9""",
    '2026Q1': """Kongsberg Automotive

Q1 2026 Q1 2025 YTD 2026 YTD 2025 FY 2025
1 Operating revenues 179.6 190.0 179.6 190.0 712.8
3 Operating profit/(loss) (EBIT) 5.5 2.2 5.5 2.2 13.6
4 EBIT margin (%) 3.1% 1.2% 3.1% 1.2% 1.9%
9 Net income 5.2 (2.2) 5.2 (2.2) 0.2
10 Cash flow from (used by) operating activities (1.4) 1.7 (1.4) 1.7 58.5
13 Free cash flow (4.7) (10.5) (4.7) (10.5) 6.7
17 Net interest-bearing debt 111.4 129.1 111.4 129.1 107.9""",
    '2026Q2': """Kongsberg Automotive

Q2 2026 Q2 2025 YTD 2026 YTD 2025 FY 2025
1 Operating revenues 193.8 192.4 373.5 382.4 712.8
3 Operating profit/(loss) (EBIT) 12.0 (2.9) 17.5 (0.7) 13.6
4 EBIT margin (%) 6.2% (1.5)% 4.7% (0.2)% 1.9%
9 Net income 5.2 (2.0) 10.4 (4.2) 0.2
10 Cash flow from (used by) operating activities 10.8 17.7 9.3 19.4 58.5
13 Net cash flow 4.3 (0.9) (0.4) (11.4) 6.5
17 Net interest-bearing debt 105.8 126.8 105.8 126.8 107.9""",
    '2026Q3': """Kongsberg Automotive

Q3 2026 Q3 2025 YTD 2026 YTD 2025 FY 2025
1 Operating revenues 185.2 162.9 558.7 545.3 712.8
3 Operating profit/(loss) (EBIT) 9.0 4.9 26.5 4.2 13.6
4 EBIT margin (%) 4.8% 3.0% 4.7% 0.8% 1.9%
9 Net income 6.4 1.6 16.8 (2.6) 0.2
10 Cash flow from (used by) operating activities 8.1 16.7 17.3 36.1 58.5
13 Net cash flow 2.2 6.6 1.8 (4.8) 6.5
17 Net interest-bearing debt 101.8 117.8 101.8 117.8 107.9"""
}
expected=[(167.5,9.4,2.8),(179.6,5.5,5.2),(193.8,12,5.2),(185.2,9,6.4)]
for (key,text),want in zip(samples.items(),expected):
    a=reports.parse(text,key)['values']
    assert tuple(a[k][0] for k in ('revenue','ebit','net'))==want
    assert ('cash' not in a and a['free'][0]==-4.7) if key=='2026Q1' else True
for broken in (text.replace('185.2','1.0'),text.replace('Net income','Unknown'),text.replace('Q3 2026','Q4 2026')):
    try: reports.parse(broken,key)
    except ValueError: pass
    else: raise AssertionError('Invalid result accepted')
pdf='https://storage.mfn.se/a/KOA_q4-2026_report.pdf'
assert dict(reports.attachments(f'<a href="{pdf}">KOA Q4 2026 REPORT</a>',reports.BASE))=={'2026Q4':pdf}
assert not list(reports.attachments('<a href="https://example.org/q4-2026-report.pdf">Report</a>',reports.BASE))
reports.read=lambda *_: b''
reports.extract=lambda _: 'Failed'
cache={'reports':{'2026Q3':{'url':reports.SEEDS['2026Q3'],'verified':'2026-11-01'}}}
out=reports.update(cache,[],'2026-12-16')
assert out['reports']==cache['reports'] and '2026Q3' in out['errors']
print('4 historical quarters, bad inputs, discovery and fallback OK')

for k,sample in samples.items():
    import re
    changed=re.sub(r'Q(\d) (20\d\d)',r'\2-Q\1',sample).replace('Operating revenues ','Operating revenue\n')
    assert reports.parse(changed,k)['values']==reports.parse(sample,k)['values']
assert dict(reports.attachments(f'<a href="{reports.BASE}2026-Q4-report.pdf">Report</a>',reports.BASE)).get('2026Q4')
reports.extract=lambda url,mode='-layout': samples['2026Q3'] if mode=='-raw' else 'unknown'
assert reports.update({},[],'2026-12-17')['reports']['2026Q3']['mode']=='raw'
print('Alternative layouts and attachment labels OK')
