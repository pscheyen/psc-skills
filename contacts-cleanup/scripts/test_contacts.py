#!/usr/bin/env python3
"""Self-check on invented contacts: python3 test_contacts.py"""
import csv, json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contacts as c
def v(fn, first='', last='', *rest): return '\r\n'.join(['BEGIN:VCARD','VERSION:3.0',f'N:{last};{first};;;',f'FN:{fn}',*rest,'END:VCARD','']) 
A = [v('Ana Ruiz','Ana','Ruiz','EMAIL;type=INTERNET:ana@x.test','TITLE:CEO'), v('Sam Lee','Sam','Lee','EMAIL:home@x.test','TEL:+1 (555) 010-0001'), v('Kim Lee','Kim','Lee','EMAIL:home@x.test'),
     v('Bo Tan','Bo','Tan','TEL:5550100002'), v('Bare Name','Bare','Name'), v('Old Co','','','ORG:Old Co;','X-ABShowAs:COMPANY'), v('Lee\u2028Way','Lee','Way','NOTE:line one\u2028line two\\, ok é'*9)]
B = [v('Ana Ruiz','Ana','Ruiz','EMAIL:ANA@x.test','TITLE:Founder','TEL:1-555-010-0003','ADR:;;1 Main St;Town;ON;;'), v('Bo Tan','Bo','Tan','TEL:5550109999'), v('Bare Name','Bare','Name','TEL:5550100004'), v('','','')]
def run(*a, ok=True):
    r = subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, cwd=d); assert (r.returncode == 0) == ok, r.stdout + r.stderr; return r.stdout + r.stderr
def mark(path, col, f):
    rows = list(csv.DictReader(open(path, encoding='utf-8-sig', newline='')))
    for r in rows: r[col] = f(r)
    with open(path, 'w', encoding='utf-8-sig', newline='') as h: w = csv.DictWriter(h, rows[0]); w.writeheader(); w.writerows(rows)
    return rows
with tempfile.TemporaryDirectory() as d:
    d = os.path.realpath(d); skill = d + '/skill'; TOOL = skill + '/scripts/contacts.py'; os.makedirs(skill + '/assets'); os.makedirs(skill + '/scripts')   # a copy, so your own saved config is never used
    shutil.copy(c.__file__, TOOL); shutil.copy(os.path.dirname(c.__file__) + '/../assets/config.example.txt', skill + '/assets')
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
    run('plan', o, d + '/live.vcf', o + '/removed-prune.vcf'); p = json.load(open(o + '/delete-plan.json')); assert p['delete'] == ['id5:ABPerson'] and len(p['keep']) == 6
    # a summary only: contacts piped in, nothing written
    before = sorted(os.listdir(d)); r = subprocess.run([sys.executable, TOOL, 'domains', '-', '-'], input=v('Zoë Six','Zoë','Six','EMAIL:zoe@six.test','ORG:Sïx;').encode(), capture_output=True, cwd=d)
    assert r.returncode == 0 and '1 six.test | Sïx' in r.stdout.decode() and sorted(os.listdir(d)) == before, r
    # chapters by domain, domain summary, and where the config is found
    W = [v('Al One','Al','One','EMAIL:al@oldvendor.test'), v('Bea Two','Bea','Two','EMAIL:bea@mail.oldvendor.test','ORG:Vendor;'), v('Cy Three','Cy','Three','EMAIL:cy@notoldvendor.test'), v('Di Four','Di','Four','EMAIL:di@gmail.com'), v('Ed Five','Ed','Five','TEL:5550100009')]
    open(d + '/w.vcf','w',newline='',encoding='utf-8').write(''.join(W)); o = d + '/w'; put = lambda path, t: open(path, 'w', encoding='utf-8').write(t); bad = d + '/bad.txt'
    names = lambda: {r['Name']: r['Chapter'] for r in csv.DictReader(open(o + '/candidates.csv', encoding='utf-8-sig', newline=''))}; cand = lambda *x, ok=True: run('candidates', o, d + '/w.vcf', '--offline', *x, ok=ok)
    put(skill + '/assets/my-contacts-config.txt', '# a note\n[Misc]\ndomains = @OldVendor.test   # another note\n')
    t = cand(); assert 'skill/assets/my-contacts-config.txt' in t and names() == {'Al One': 'Misc', 'Bea Two': 'Misc'}, (t, names())   # subdomain yes, look-alike no
    t = run('domains', o, d + '/w.vcf'); R = {r['Domain']: r for r in csv.DictReader(open(o + '/domains.csv', encoding='utf-8-sig', newline=''))}
    assert set(R) == {'oldvendor.test','mail.oldvendor.test','notoldvendor.test'} and R['oldvendor.test']['Already in'] == 'Misc' and not R['notoldvendor.test']['Already in'] and R['mail.oldvendor.test']['Companies'] == 'Vendor' and '1 with no email' in t, (R, t)
    put(d + '/my-contacts-config.txt', '[Settings]\nPersonal domains = oldvendor.test\nprotect surnames = One\n[Local]\nwords = “vendor”,\n   five\n[Stars]\nwords = notold*\n[Pat]\npattern = \\bdi\\b\n')
    t = cand(); assert 'Misc' not in t and names() == {'Bea Two': 'Local', 'Ed Five': 'Local', 'Cy Three': 'Stars', 'Di Four': 'Pat'}, (t, names())   # working folder wins; whole words, wrapped lines, curly quotes, star, pattern
    t = run('domains', o, d + '/w.vcf'); assert '2 personal email domains' in t and 'gmail.com 1' in t, t                          # added to the built-in list, not replacing it
    head = lambda f: next(csv.reader(open(f, encoding='utf-8-sig', newline=''))); assert head(o + '/candidates.csv')[2] == 'Chapter' and head(o + '/candidates.csv')[-1] == 'ID' == head(d + '/out/review.csv')[-1]
    yes = ['CEO', 'Co-Founder', 'Owner', 'CFO / CIO', 'Chief Operating Officer', 'Chief Officer', 'Chief Human Resources Officer', 'President', 'Sr. VP', 'Vice-President, Sales', 'SVP Eng']
    no = ['Product Owner', 'Chief Architect', 'Chief of Staff', 'Executive Assistant to the CEO', 'Director', 'Account Executive', 'VPN Engineer', '']
    T = lambda L: open(d + '/t.vcf', 'w', newline='', encoding='utf-8').write(''.join(v(f'P{i} X', f'P{i}', 'X', 'ORG:Acme;', 'TITLE:' + c.esc(x)) for i, x in enumerate(L)))
    def flagged(text): put(d + '/t.txt', text); run('candidates', d + '/tt', d + '/t.vcf', '--offline', '--config', d + '/t.txt'); return {r['Title'] for r in csv.DictReader(open(d + '/tt/candidates.csv', encoding='utf-8-sig', newline='')) if 'founder or executive' in r['Reasons to keep']}
    T(yes + no); assert flagged('[A]\nwords = acme\n') == set(yes), flagged('[A]\nwords = acme\n') ^ set(yes)
    assert flagged('[A]\nwords = acme\n[Settings]\nkeep titles = director\n') == {'Director'} and not flagged('[A]\nwords = acme\n[Settings]\nkeep titles =\n')
    flagged('[A]\nwords = acme\n'); mark(d + '/tt/candidates.csv', 'Delete?', lambda r: 'y' if r['Title'] in ('CEO', 'Director') else ''); t = run('prune', d + '/tt', d + '/t.vcf'); assert t.count('NOTE:') == 1 and 'P0 X' in t, t
    x = open(skill + '/assets/config.example.txt').read(); put(d + '/x.txt', x.replace('#keep titles', 'keep titles').replace('#    cio', '    cio')); s = c.settings(d + '/x.txt'); assert s['keep_titles'] == c.DEFAULTS['keep_titles'] and s['protect_surnames'] == ['Example'], s   # the shown list is the built-in one
    cand('--config', skill + '/assets/config.example.txt')                                                    # the example works as copied
    for text, says in (('[X]\nwords =\n', 'needs'), ('[X]\nword = a\n', 'word'), ('[X]\npattern = a(b\n', 'pattern'), ('words = a\n', 'plain text'), ('[X]\nwords = a\n[X]\nwords = b\n', 'X'), ('[Settings]\nsplit max cards = lots\n', 'split max cards'), ('[Settings]\nmerge covered cards = maybe\n', 'yes or no'), ('[Settings]\ncandidate sections = chapter\n', 'candidate sections')):
        put(bad, text); t = cand('--config', bad, ok=False); assert says in t and 'Traceback' not in t, (text, t)
    r = c.re.compile(c.re.search(r'pattern = (\S+)', open(skill + '/assets/config.example.txt').read())[1]); assert r.search('acme.example') and not r.search('sales.acme.example')   # the documented regex does what it says
    os.remove(d + '/my-contacts-config.txt'); put(d + '/my-contacts-config.json', '{}'); t = cand(ok=False); assert 'older format' in t, t        # never silently ignore an old file
print('all checks passed')
