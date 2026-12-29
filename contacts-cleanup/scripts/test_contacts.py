#!/usr/bin/env python3
"""Self-check on invented contacts: python3 test_contacts.py"""
import csv, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contacts as c
def v(fn, first='', last='', *rest): return '\r\n'.join(['BEGIN:VCARD','VERSION:3.0',f'N:{last};{first};;;',f'FN:{fn}',*rest,'END:VCARD','']) 
A = [v('Ana Ruiz','Ana','Ruiz','EMAIL;type=INTERNET:ana@x.test','TITLE:CEO'), v('Sam Lee','Sam','Lee','EMAIL:home@x.test','TEL:+1 (555) 010-0001'), v('Kim Lee','Kim','Lee','EMAIL:home@x.test'),
     v('Bo Tan','Bo','Tan','TEL:5550100002'), v('Bare Name','Bare','Name'), v('Old Co','','','ORG:Old Co;','X-ABShowAs:COMPANY'), v('Lee\u2028Way','Lee','Way','NOTE:line one\u2028line two\\, ok é'*9)]
B = [v('Ana Ruiz','Ana','Ruiz','EMAIL:ANA@x.test','TITLE:Founder','TEL:1-555-010-0003','ADR:;;1 Main St;Town;ON;;'), v('Bo Tan','Bo','Tan','TEL:5550109999'), v('Bare Name','Bare','Name','TEL:5550100004'), v('','','')]
def run(*a, ok=True):
    r = subprocess.run([sys.executable, c.__file__, *a], capture_output=True, text=True); assert (r.returncode == 0) == ok, r.stdout + r.stderr; return r.stdout + r.stderr
def mark(path, col, f):
    rows = list(csv.DictReader(open(path, encoding='utf-8-sig', newline='')))
    for r in rows: r[col] = f(r)
    with open(path, 'w', encoding='utf-8-sig', newline='') as h: w = csv.DictWriter(h, rows[0]); w.writeheader(); w.writerows(rows)
    return rows
with tempfile.TemporaryDirectory() as d:
    for n, x in (('a', A), ('all', A + B)): open(f'{d}/{n}.vcf', 'w', newline='', encoding='utf-8').write(''.join(x))
    o = d + '/out'; run('build', o, d + '/a.vcf', d + '/all.vcf', ok=False); run('build', o, d + '/all.vcf'); M = c.parse(o + '/merged.vcf'); by = lambda n, L: [x for x in L if c.full(x) == n]
    assert len(M) == 8, len(M)                                                    # Ana and Bare merge; blank dropped; Bo stays as two
    ana, = by('Ana Ruiz', M); assert len(c.get(ana,'EMAIL')) == 1 and c.get(ana,'ADR') and 'Founder' in c.texts(ana,'NOTE')[0] and c.one(ana,'TITLE') == 'CEO'
    assert len(by('Bo Tan', M)) == 2 and len(by('Sam Lee', M)) == 1               # no shared proof; couple sharing an email
    rows = mark(o + '/review.csv', 'Decision', lambda r: 'merge' if r['Name'] == 'Bo Tan' else ''); assert len(rows) == 4
    run('decide', o); D = c.parse(o + '/decided.vcf'); bo, = by('Bo Tan', D); assert len(c.get(bo,'TEL')) == 2 and len(D) == 7
    run('candidates', o, o + '/decided.vcf', '--offline'); mark(o + '/candidates.csv', 'Delete?', lambda r: 'y'); run('prune', o, o + '/decided.vcf')
    F = c.parse(o + '/final.vcf'); assert len(F) == 6 and not by('Old Co', F) and len(c.parse(o + '/removed-prune.vcf')) == 1
    mark(o + '/candidates.csv', 'Delete?', lambda r: 'maybe'); run('prune', o, o + '/decided.vcf', ok=False)   # unclear marks stop, never guess
    t = run('compare', o + '/final.vcf', d + '/a.vcf'); assert '1 not in base' in t and 'NEW  Old Co' in t, t
    fin = open(o + '/final.vcf', newline='', encoding='utf-8').read(); one = v('Sam Lee','Sam','Lee','EMAIL:home@x.test','CATEGORIES:card')   # a returned second copy, and one card gone
    open(d + '/cloud.vcf', 'w', newline='', encoding='utf-8').write(fin.replace('FN:Kim Lee', 'FN:Kim Gone') + one)
    t = run('match', o + '/final.vcf', d + '/cloud.vcf', ok=False); assert '1 x Sam Lee' in t and 'kim gone' in t.lower() and '1 x Kim Lee' in t, t
    assert 'MATCH' in run('match', o + '/final.vcf', o + '/final.vcf')
    run('split', o, d + '/cloud.vcf'); import glob; assert not any('CATEGORIES:card' in open(f, encoding='utf-8').read() for f in glob.glob(o + '/google-import/*.vcf'))
    live = ''.join(x.replace('END:VCARD', f'X-ABUID:id{i}:ABPerson\r\nEND:VCARD') for i, x in enumerate(A)); open(d + '/live.vcf','w',newline='',encoding='utf-8').write(live)
    run('plan', o, d + '/live.vcf', o + '/removed-prune.vcf'); import json; p = json.load(open(o + '/delete-plan.json')); assert p['delete'] == ['id5:ABPerson'] and len(p['keep']) == 6
print('all checks passed')
