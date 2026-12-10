#!/usr/bin/env python3
"""Tie-break study: when all three policies are GO, what does each ranking pick?
v1.0 (2026-12-09); v1.1 (2026-12-10): also saves the full headline text; v1.2 (2026-12-10): repo path is an argument, output goes to runs/tiebreak-study.json. Needs playwright + Chrome.
v1.3 (2026-12-10): reads the preferred run from the v1.7 headline ("prefer X.")."""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
repo = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
sys.path.insert(0, str(repo))
from netlab.model import load_policy, load_scenario, simulate
from netlab.metrics import with_metrics
from netlab.scenarios import PUBLIC
pols = {'Recommended': repo / 'policy.json', 'Alternative': repo / 'alternative.json', 'Starter': repo / 'analysis/starter-policy.json'}
cases = [(n, sc, None) for n, sc in PUBLIC.items()]
for f in sorted((repo / 'rehearsal/cases').glob('[de]*.json')):
    cases.append((f.stem, load_scenario(f), f))
for f in sorted((repo / 'stress').glob('stress-*.json')):
    cases.append((f.stem, load_scenario(f), f))
out = []
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome")
    for name, sc, f in cases:
        items = []
        if f: items.append([f.name, json.loads(f.read_text())])
        res = {}
        for lab, pf in pols.items():
            r = with_metrics(simulate(sc, load_policy(pf))); res[lab] = r
            items.append([f'{name}-{lab}.json', r])
        pg = b.new_page(); pg.goto((repo / 'ops/index.html').as_uri())
        pg.evaluate("([items]) => { let n=0; for (const [a,o] of items) n += ingest(o,a); afterLoad(n); }", [items])
        cards = pg.evaluate("() => [...document.querySelectorAll('.card')].map(c => [c.querySelector('h3').textContent, c.querySelector('.badge').textContent])")
        head = pg.evaluate("() => (document.querySelector('.compare, .headline, #compare')||{}).textContent || ''")
        pg.close()
        verdict = dict(cards)
        ttl = {c.id: c.ttl_ms for c in sc.commands}
        row = {"case": name, "verdicts": verdict, "head": head, "pick_now": head.split('prefer ')[1].split(' (')[0].split('.')[0] if 'prefer ' in head else None}
        for lab, r in res.items():
            done = r['upload_complete_ms']
            clip_h = (sc.limit_ms - done) / sc.limit_ms if done is not None and done <= sc.limit_ms else -1
            margins = [(ttl[k] - v['latency_ms']) / ttl[k] for k, v in r['commands'].items() if v['status'] == 'delivered']
            m = r.get('command_metrics', {})
            row[lab] = dict(clip_h=round(clip_h, 3), upd_h=round(min(margins), 3) if margins else None,
                            p50=m.get('p50_ms'), p99=m.get('p99_ms'), delivered=len(margins), done=done)
        out.append(row)
    b.close()
(repo / 'runs').mkdir(exist_ok=True); json.dump(out, open(repo / 'runs/tiebreak-study.json', 'w'), indent=1)
allgo = [r for r in out if set(r['verdicts'].values()) == {'GO'} and len(r['verdicts']) == 3]
print(f"{len(out)} cases; all three GO in {len(allgo)}: {[r['case'] for r in allgo]}")
for r in out:
    v = r['verdicts']
    if list(v.values()).count('GO') >= 2:
        print(f"\n{r['case']}: verdicts {v} | page picks now: {r['pick_now']}")
        for lab in pols:
            x = r[lab]; print(f"   {lab:<12} {v.get(lab)}: clip spare {x['clip_h']*100:5.1f}% | worst update spare {x['upd_h']*100 if x['upd_h'] is not None else float('nan'):5.1f}% | p50 {x['p50']} p99 {x['p99']} | delivered {x['delivered']}")
