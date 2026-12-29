#!/usr/bin/env python3
"""Merge, review, prune, compare and split vCard files. Standard library only. Never touches live contacts.

build      OUT FILE.vcf           merge duplicates within one address book    -> merged.vcf, review.csv, merge-log.csv
decide     OUT                    apply the Decision column of review.csv      -> decided.vcf, removed-review.vcf
domains    OUT FILE.vcf           email domains and how many contacts use each -> domains.csv
                                  (domains - - reads contacts piped in and writes no file)
candidates OUT FILE.vcf           list likely-stale contacts                   -> candidates.csv
prune      OUT FILE.vcf           remove rows marked y in candidates.csv       -> final.vcf, removed-prune.vcf
compare    BASE.vcf OTHER.vcf...  what OTHER has that BASE lacks
match      A.vcf B.vcf            strict two-way check: same people, same number of copies, same details
split      OUT FILE.vcf           numbered chunks for Google                   -> google-import/
plan       OUT LIVE.vcf REMOVE.vcf  match cards to live IDs                    -> delete-plan.json
Options: --config FILE   --offline (skip DNS checks)
Without --config: my-contacts-config.txt in the current folder, then in this skill's assets folder, then the defaults.
"""
import argparse, base64, collections as C, configparser, csv, difflib, hashlib, itertools, json, os, re, shutil, subprocess, sys, tempfile, unicodedata
from concurrent.futures import ThreadPoolExecutor

SINGLE = ('N','FN','ORG','TITLE','NICKNAME','BDAY','PHOTO','X-ABShowAs','X-MAIDENNAME','X-PHONETIC-FIRST-NAME','X-PHONETIC-MIDDLE-NAME','X-PHONETIC-LAST-NAME','X-PHONETIC-ORG')
LABEL = {'TITLE':'Job title','NICKNAME':'Nickname','BDAY':'Birthday'}
COUNTRY = {'ca':'canada','us':'usa','united states':'usa','united states of america':'usa','uk':'united kingdom','gb':'united kingdom'}

# ---------- vCard reading and writing ----------
def unesc(v): return re.sub(r'\\(.)', lambda m: '\n' if m[1] in 'nN' else m[1], v, flags=re.S)
def esc(v): return re.sub(r'\r\n|[\r\n]', r'\\n', re.sub(r'([\\;,])', r'\\\1', v or ''))
def parts(v, n=0): x = [unesc(p) for p in re.split(r'(?<!\\);', v)]; return x + ['']*(n-len(x))

def parse(path):
    t = (sys.stdin.buffer.read().decode('utf-8-sig') if path == '-' else open(path, newline='', encoding='utf-8-sig').read()).replace('\r\n','\n').replace('\r','\n')
    t = re.sub(r'\n[ \t]', '', t); out = []; cur = None
    for line in t.split('\n'):                      # not splitlines(): notes may contain U+2028
        if line.upper() == 'BEGIN:VCARD': cur = []
        elif line.upper() == 'END:VCARD':
            lab = {g:v for g,p,_,v in cur if g and p == 'X-ABLabel'}; adr = {g:v for g,p,_,v in cur if g and p == 'X-ABADR'}
            out.append([dict(p=p, v=v, params=ps, label=lab.get(g), adr=adr.get(g)) for g,p,ps,v in cur
                        if p not in ('X-ABLabel','X-ABADR','VERSION','PRODID','UID','X-ABUID','REV')])
            uid = [v for _,p,_,v in cur if p == 'X-ABUID']; UIDS[id(out[-1])] = uid[0] if uid else None; cur = None
        elif line.strip():
            m = re.match(r'(?:([\w-]+)\.)?([\w-]+)((?:;(?:[^:;"]|"[^"]*")*)*):(.*)$', line, re.S)
            if not m or cur is None: sys.exit(f'{path}: cannot read line: {line[:80]!r}')
            if 'QUOTED-PRINTABLE' in m[3].upper(): sys.exit(f'{path}: vCard 2.1 file; re-export as vCard 3.0')
            cur.append((m[1], m[2], m[3].split(';')[1:], m[4]))
    if cur is not None: sys.exit(f'{path}: file ends in the middle of a card')
    return out
UIDS = {}

def write(cards, path):
    with open(path, 'w', newline='', encoding='utf-8') as h:
        for card in cards:
            lines = ['BEGIN:VCARD','VERSION:3.0']; n = 0
            for x in card:
                g = ''
                if x['label'] or x['adr']: n += 1; g = f'item{n}.'
                lines.append(g + ';'.join([x['p']] + x['params']) + ':' + x['v'])
                if x['label']: lines.append(f"{g}X-ABLabel:{x['label']}")
                if x['adr']: lines.append(f"{g}X-ABADR:{x['adr']}")
            for line in lines + ['END:VCARD']:
                b = line.encode(); room = 75; lead = ''
                while b:
                    k = min(room, len(b))
                    while k < len(b) and b[k] & 0xC0 == 0x80: k -= 1
                    h.write(lead + b[:k].decode() + '\r\n'); b = b[k:]; room = 74; lead = ' '

# ---------- comparing ----------
def norm(s):
    try: s = s.encode('cp1252').decode('utf-8')     # repair names such as "MuÃ±oz"
    except (UnicodeEncodeError, UnicodeDecodeError): pass
    s = ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))
    return re.sub(r'[\W_]+', ' ', s.casefold()).strip()
def get(card, p): return [x for x in card if x['p'] == p]
def one(card, p): x = get(card, p); return x[0]['v'] if x else ''
def texts(card, p): return [unesc(x['v']).strip() for x in get(card, p)]
def full(card): return unesc(one(card,'FN')).strip() or ' '.join(filter(None, texts(card,'EMAIL')[:1])) or '(no name)'
def org(card): return parts(one(card,'ORG'), 2)[0]
def name(card):
    n = parts(one(card,'N'), 5); k = norm(n[1] + ' ' + n[0])
    return k or ('org:' + norm(org(card)) if norm(org(card)) else '')
def tel(v):
    v = unesc(v); m = re.search(r'(?:ext?\.?|x|#|;|,)\s*(\d+)\D*$', v, re.I)
    b = re.sub(r'\D', '', v[:m.start()] if m else v)
    if len(b) == 11 and b[0] == '1': b = b[1:]      # shortcut: assumes NANP country code 1; other national/international pairs stay separate
    return (b, m[1] if m else '') if b else (v.strip(), '')
def evidence(card): return {e.lower() for e in texts(card,'EMAIL') if e} | {t for t in (tel(x['v'])[0] for x in get(card,'TEL')) if len(t) >= 7}
def address(v): a = [norm(p) for p in parts(v, 7)][:7]; a[6] = COUNTRY.get(a[6], a[6]); return tuple(a)
def within(a, b):                                   # same address, a no more detailed than b
    if a[6] and b[6] and a[6] != b[6]: return False
    return set(' '.join(a[:6]).split()) <= set(' '.join(b[:6]).split())
def key(x):
    p, v = x['p'], unesc(x['v']).strip()
    if p == 'EMAIL': return v.lower()
    if p == 'TEL': return tel(x['v']), any('FAX' in q.upper() for q in x['params'])
    if p == 'URL': return re.sub(r'^(https?://)?(www\.)?', '', v.lower()).rstrip('/')
    if p == 'ADR': return address(x['v'])
    if p == 'X-ABRELATEDNAMES': return norm(v), (x['label'] or '').lower()
    if p == 'X-ABDATE': return v, x['label']
    if p == 'NOTE': return re.sub(r'\s+', ' ', v)
    return v.lower(), tuple(sorted(q.lower() for q in x['params'] if not q.lower().startswith('type=pref')))
def blank(card): return not any(x['v'].strip(' ;') for x in card)
def missing(src, dst):
    """Values on src that are not on dst. Photos and names are handled separately."""
    out = []; blob = norm(' \n '.join(unesc(x['v']) for x in dst if x['p'] != 'PHOTO')); keys = C.defaultdict(list)
    for x in dst: keys[x['p']].append(key(x))
    for x in src:
        p = x['p']
        if p in ('N','FN','X-ABShowAs','PHOTO') or not x['v'].strip(' ;'): continue
        if p in SINGLE: ok = all(norm(q) in blob for q in parts(x['v']))
        elif p == 'NOTE': ok = any(key(x) in k for k in keys[p])
        elif p == 'ADR': ok = any(within(key(x), k) for k in keys[p])
        else: ok = key(x) in keys[p]
        if not ok: out.append((p, unesc(x['v'])))
    return out
def cid(card): return hashlib.sha1(repr([(x['p'], x['v'], x['params'], x['label']) for x in card]).encode()).hexdigest()[:12]

# ---------- merging ----------
def looks_different(a, b):
    if a == b: return False
    if not shutil.which('sips'): return True
    with tempfile.TemporaryDirectory() as d:
        px = []
        for i, im in enumerate((a, b)):
            p = f'{d}/{i}'; open(p,'wb').write(im); subprocess.run(['sips','-s','format','bmp','-z','16','16',p,'--out',p+'.bmp'], capture_output=True)
            if not os.path.exists(p+'.bmp'): return True
            q = open(p+'.bmp','rb').read(); px.append(q[int.from_bytes(q[10:14],'little'):])
        return sum(abs(x-y) for x, y in zip(*px)) / max(1, min(map(len, px))) > 5
def garbled(card): n = unesc(one(card,'N')); return any(c in n for c in 'ÃÂ') and norm(n) != norm(n.replace('Ã','').replace('Â',''))
def merge(src, cfg):
    """Combine cards; the first card wins conflicts. Returns card, conflicting details, dropped photos."""
    src = sorted(src, key=garbled); base = src[0]; out = []; extra = []; photos = []; n = parts(one(base,'N'), 5)[:5]
    for g in src[1:]:
        m = parts(one(g,'N'), 5)
        for k in (2, 3, 4):
            if m[k] and not n[k] and any(n[:2]): n[k] = m[k]
        if full(g) != full(base) and norm(full(g)) != norm(full(base)) and norm(full(g)) not in map(norm, texts(base,'NICKNAME')): extra.append('Name: ' + full(g))
    co = bool(get(base,'X-ABShowAs')); person = ' '.join(filter(None, (n[3], n[1], n[2], n[0], n[4])))
    F = lambda p, v: dict(p=p, v=v, params=[], label=None, adr=None)
    out += [F('N', ';'.join(map(esc, n))), F('FN', one(base,'FN') if co or not person else esc(person))]
    for p in SINGLE[2:]:
        vals = [x for g in src for x in get(g, p) if x['v'].strip(' ;')]
        if not vals or p == 'X-ABShowAs' and not co: continue
        x = dict(vals[0])
        if p == 'PHOTO':
            for y in vals[1:]:
                if y['v'] != x['v'] and y['v'] not in photos: photos.append(y['v'])
        elif p == 'ORG':
            o = parts(x['v'], 2)[:2]
            for y in vals[1:]:
                q = parts(y['v'], 2)
                if norm(q[0]) == norm(o[0]) and not o[1]: o[1] = q[1]
                extra += [f'{l}: {a}' for l, a, b in (('Company', q[0], o[0]), ('Department', q[1], o[1])) if norm(a) and norm(a) != norm(b)]
            x['v'] = ';'.join(map(esc, o))
        elif p != 'X-ABShowAs': extra += [f"{LABEL.get(p,p)}: {unesc(y['v']).strip()}" for y in vals[1:] if norm(unesc(y['v'])) != norm(unesc(x['v']))]
        out.append(x)
    for x in (x for g in src for x in g):
        p = x['p']
        if p in SINGLE or p == 'NOTE' or not x['v'].strip(' ;'): continue
        have = get(out, p); k = key(x)
        if p == 'ADR':
            if any(within(k, key(h)) for h in have): continue
            weaker = next((h for h in have if within(key(h), k)), None)
            if weaker: weaker['v'] = x['v']; weaker['adr'] = x['adr'] or weaker['adr']; continue
        elif any(k == key(h) for h in have): continue
        out.append(dict(x, params=[q for q in x['params'] if q.lower() != 'type=pref'] + ([] if have or p == 'X-SOCIALPROFILE' else ['type=pref'])))
    notes = []
    for x in (x for g in src for x in get(g,'NOTE')):
        k = key(x)
        if not k or any(k in key(z) for z in notes): continue
        notes = [z for z in notes if key(z) not in k] + [x]
    uniq = list({norm(e): e for e in reversed(extra)}.values())[::-1]; t = [unesc(x['v']) for x in notes]
    if uniq and cfg['conflicts_to_note']: t.append('Also listed before merging:\n' + '\n'.join(uniq))
    if t: out.append(F('NOTE', esc('\n\n'.join(t))))
    return out, uniq, photos
def merge_checked(src, cfg, outdir):
    card, extra, photos = merge(src, cfg)
    if cfg['conflicts_to_note']:
        lost = [m for s in src for m in missing(s, card)]
        if lost: sys.exit(f'STOPPED: merging {full(card)} would lose {lost[:3]}')
    kept = one(card,'PHOTO'); saved = 0
    for ph in photos:
        im = base64.b64decode(ph)
        if looks_different(base64.b64decode(kept), im):
            d = outdir + '/other-photos'; os.makedirs(d, exist_ok=True); ext = 'png' if im[:4] == b'\x89PNG' else 'jpg'
            open(f"{d}/{re.sub(r'[/:]', '-', full(card))} {hashlib.sha1(im).hexdigest()[:6]}.{ext}", 'wb').write(im); saved += 1
    return card, extra, saved

def middle_clash(a, b):
    a, b = parts(one(a,'N'), 5), parts(one(b,'N'), 5); gen = {'jr','sr','ii','iii'}; s, t = norm(a[4]), norm(b[4]); x, y = norm(a[2]), norm(b[2])
    return bool({s, t} & gen and s != t or x and y and x[0] != y[0])
def match(cards, cfg):
    P = list(range(len(cards))); nm = [name(c) for c in cards]; ev = [evidence(c) for c in cards]; why = C.defaultdict(set); review = []
    def find(x):
        while P[x] != x: x = P[x]
        return x
    def join(a, b, w):
        a, b = sorted((find(a), find(b))); why[a] |= {w} | why.pop(b, set()) if a != b else {w}; P[b] = a
    same = C.defaultdict(set)
    for i, c in enumerate(cards):
        for k in {nm[i], norm(full(c)).replace(' ','')} - {''}: same[k].add(i)
    for ids in same.values():
        for a, b in itertools.combinations(sorted(ids), 2):
            if find(a) == find(b): continue
            if ev[a] & ev[b] and not middle_clash(cards[a], cards[b]): join(a, b, 'same name, shared email or phone')
            elif cfg['merge_covered_cards'] and not middle_clash(cards[a], cards[b]) and (not missing(cards[a], cards[b]) or not missing(cards[b], cards[a])): join(a, b, 'same name, one card adds nothing')
    used = set()
    for ids in same.values():
        g = tuple(sorted({find(i) for i in ids}))
        if len(g) > 1 and g not in used: used.add(g); review.append((g, 'Same name, details do not confirm a match'))
    ix = C.defaultdict(set); seen = set()
    for i in range(len(cards)):
        for v in ev[i]: ix[v].add(find(i))
    for v, ids in ix.items():
        for a, b in itertools.combinations(sorted(ids), 2):
            x, y = nm[a].replace('org:',''), nm[b].replace('org:',''); X, Y = x.split() or [''], y.split() or ['']
            if x == y or (a, b) in seen: continue
            alike = difflib.SequenceMatcher(None, x, y).ratio() >= .85 or set(X) <= set(Y) or set(Y) <= set(X)
            first = X[0] == Y[0] and len(ids) <= cfg['switchboard_threshold']   # surname change; ignore office switchboards
            last = X[-1] == Y[-1] and (X[0].startswith(Y[0][:3]) or Y[0].startswith(X[0][:3]))
            if '@' in v or alike or first or last: seen.add((a, b)); review.append(((a, b), 'Different names, shared ' + v))
    return find, why, review

# ---------- commands ----------
def rows_out(path, head, rows):
    if os.path.exists(path):                        # never overwrite someone's decisions
        n = 1
        while os.path.exists(f'{path}.old{n}'): n += 1
        os.rename(path, f'{path}.old{n}'); print(f'kept previous {os.path.basename(path)} as .old{n}')
    with open(path, 'w', newline='', encoding='utf-8-sig') as h: w = csv.writer(h); w.writerow(head); w.writerows(rows)
def rows_in(path):
    raw = open(path,'rb').read()
    try: t = raw.decode('utf-8-sig')
    except UnicodeDecodeError: sys.exit(f'{path} is not UTF-8; re-export it as "CSV UTF-8"')
    lines = t.replace('\r\n','\n'); d = max(',;\t', key=lines.split('\n')[0].count)
    return [{k: (v or '').strip() for k, v in r.items()} for r in csv.DictReader(lines.splitlines(True) if '\u2028' not in lines else [l+'\n' for l in lines.split('\n')], delimiter=d)]
def details(c): j = lambda p: ' | '.join(texts(c, p)); return [full(c), ' - '.join(q for q in parts(one(c,'ORG')) if q), j('TITLE'), j('EMAIL'), j('TEL'), ' | '.join(', '.join(q for q in parts(x['v']) if q).replace('\n',' ') for x in get(c,'ADR')), j('NOTE').replace('\n',' / ')[:300]]
DETAIL = ['Name','Company','Title','Emails','Phones','Address','Note']
def save(cards, path, expect):
    cards = sorted(cards, key=lambda c: norm(full(c))); write(cards, path); back = parse(path)
    if list(map(cid, back)) != list(map(cid, cards)) or len(back) != expect: sys.exit(f'STOPPED: {path} did not read back correctly')
    print(f'{os.path.basename(path)}: {len(back)} contacts')

def build(a, cfg):
    source = parse(a.files[0]); print(f'{os.path.basename(a.files[0])}: {len(source)} cards')
    cards = [c for c in source if not blank(c)]     # one blank card makes Apple's parser skip others
    find, why, review = match(cards, cfg); G = C.defaultdict(list)
    for i in range(len(cards)): G[find(i)].append(i)
    R = {r: merge_checked([cards[i] for i in ids], cfg, a.out) if len(ids) > 1 else (cards[r], [], 0) for r, ids in G.items()}
    save([R[r][0] for r in R], a.out + '/merged.vcf', len(G))
    rows_out(a.out + '/merge-log.csv', ['Name','Cards','Reason','Differences kept in note'], [[full(R[r][0]), len(ids), '; '.join(sorted(why[r])), '; '.join(R[r][1])] for r, ids in G.items() if len(ids) > 1])
    rows = [['', '', n, w] + details(R[r][0]) + [cid(R[r][0])] for n, (g, w) in enumerate(sorted(review, key=lambda t: (t[1][:4], full(cards[t[0][0]]))), 1) for r in g]
    rows_out(a.out + '/review.csv', ['Decision','New name','Group','Why'] + DETAIL + ['ID'], rows)
    print(f'{len(source)} cards -> {len(G)} contacts ({len(source)-len(cards)} blank dropped); {len(review)} groups to review; {sum(x[2] for x in R.values())} alternate photos saved. Every source value was found on the merged card.')

def rename(card, new):
    card = [dict(x) for x in card]; first, _, last = new.rpartition(' ')
    if get(card,'X-ABShowAs'): first = last = ''
    get(card,'N')[0]['v'] = ';'.join(map(esc, (last, first, '', '', ''))); get(card,'FN')[0]['v'] = esc(new); return card
def decide(a, cfg):
    cards = parse(a.out + '/merged.vcf'); at = {cid(c): i for i, c in enumerate(cards)}; act = {}; new = {}; groups = C.defaultdict(list)
    for r in rows_in(a.out + '/review.csv'):
        d = r['Decision'].lower() or 'keep'; i = at.get(r['ID'])
        if d not in ('keep','merge','delete'): sys.exit(f"Group {r['Group']}: Decision must be keep, merge or delete, not {d!r}")
        if i is None: sys.exit(f"Group {r['Group']}: {r['Name']} is not in merged.vcf; was review.csv made from another build?")
        if act.get(i, d) != d and 'keep' not in (act[i], d): sys.exit(f"{r['Name']} is marked both {act[i]} and {d}")
        if d != 'keep' or i not in act: act[i] = d
        if r['New name']: new[i] = r['New name']
        if d == 'merge': groups[r['Group']].append(i)
    P = {i: i for g in groups.values() for i in g}
    def find(x):
        while P[x] != x: x = P[x]
        return x
    for g, ids in groups.items():
        if len(set(ids)) < 2: sys.exit(f'Group {g}: merge needs at least two rows marked merge')
        for i in ids[1:]: P[find(i)] = find(ids[0])
    sets = C.defaultdict(list)
    for i in P: sets[find(i)].append(i)
    gone = {i for i, d in act.items() if d == 'delete'}; out = [rename(c, new[i]) if i in new else c for i, c in enumerate(cards) if i not in gone and i not in P]
    for ids in sets.values():
        card = merge_checked([cards[i] for i in sorted(ids)], cfg, a.out)[0]; nn = [new[i] for i in ids if i in new]; out.append(rename(card, nn[0]) if nn else card)
    save(out, a.out + '/decided.vcf', len(cards) - len(gone) - len(P) + len(sets)); save([cards[i] for i in gone], a.out + '/removed-review.vcf', len(gone))

def dead_domains(domains):
    """Only reports a domain as dead when two public resolvers agree. Sends domain names only."""
    if not shutil.which('dig'): print('dig not found: dead-domain check skipped'); return {}
    def ask(d, t, srv):
        r = subprocess.run(['dig','@'+srv,'+time=2','+tries=2',d,t], capture_output=True, text=True).stdout; m = re.search(r'status: (\w+)', r)
        return m[1] if m else 'TIMEOUT', [l.split(None,4)[4] for l in r.splitlines() if l and l[0] != ';' and len(l.split(None,4)) == 5 and l.split()[3] == t]
    def check(d):
        if not re.fullmatch(r'[a-z0-9.-]+\.[a-z0-9-]{2,}', d): return d, None
        res = []
        for srv in ('1.1.1.1','8.8.8.8'):
            s, mx = ask(d,'MX',srv)
            if mx and any(x.split()[-1] != '.' for x in mx): return d, None
            if s == 'NOERROR' and not mx and (ask(d,'A',srv)[1] or ask(d,'AAAA',srv)[1]): return d, None
            res.append({'NOERROR':'accepts no email','NXDOMAIN':'domain does not exist'}.get(s, 'unclear' if s == 'TIMEOUT' else 'domain not responding'))
        return d, res[0] if 'unclear' not in res else None
    with ThreadPoolExecutor(16) as t: return {d: r for d, r in t.map(check, sorted(domains)) if r}
def dom(c): return [e.lower().rsplit('@',1)[-1] for e in texts(c,'EMAIL') if '@' in e]
def old_domain(ch, d): return any(d == x or d.endswith('.' + x) for x in ch['domains']) or any(r.search(d) for r in ch['find'])
def in_chapter(ch, c): return any(old_domain(ch, d) for d in dom(c)) or any(r.search(v) for r in ch['find'] for p in ('FN','ORG','TITLE','NOTE') for v in texts(c, p))
def domains(a, cfg):
    cards = parse(a.files[0]); per = set(cfg['personal_domains']); by = C.defaultdict(list); [by[d].append(c) for c in cards for d in set(dom(c))]
    rows = [['', d, len(cs), '; '.join(n for n, _ in C.Counter(filter(None, map(org, cs))).most_common(3)), '; '.join(map(full, cs[:5])), '; '.join(ch['name'] for ch in cfg['chapters'] if old_domain(ch, d))] for d, cs in sorted(by.items(), key=lambda t: (-len(t[1]), t[0])) if d not in per]
    if a.out != '-': rows_out(a.out + '/domains.csv', ['Chapter','Domain','Contacts','Companies','Examples','Already in'], rows)
    print(f"{len(rows)} domains, {sum(not r[5] for r in rows)} not in a chapter yet. Left out: {sum(d in per for d in by)} personal email domains, {sum(not dom(c) for c in cards)} with no email")
    print('Personal:', ', '.join(f'{d} {len(cs)}' for d, cs in sorted(by.items(), key=lambda t: -len(t[1])) if d in per) or 'none')
    for r in rows[:40]: print(f'  {r[2]:4} {r[1]} | {r[3]}' + (f' [{r[5]}]' if r[5] else ''))
def candidates(a, cfg):
    cards = parse(a.files[0]); S = cfg['candidate_sections']; per = set(cfg['personal_domains'])
    dead = dead_domains({d for c in cards for d in dom(c)} - per) if 'dead_domains' in S and not a.offline else {}; rows = []
    titles = [word(t) for t in cfg['keep_titles']]; prot = {norm(n) for n in cfg['protect_names']}; sur = {norm(n) for n in cfg['protect_surnames']}
    for c in cards:
        hits = [(k, ch['name']) for k, ch in enumerate(cfg['chapters']) if in_chapter(ch, c)]
        ds = dom(c); bad = [d for d in ds if d in dead]; co = bool(get(c,'X-ABShowAs')) or bool(norm(org(c))) and norm(org(c)) == norm(full(c)); found = []
        if co: found.append(('companies', 0, 'Company', 'has email or phone' if evidence(c) else 'no email or phone'))
        if bad and len(bad) == len(ds): found.append(('dead_domains', 0, 'Dead email domain', '; '.join(sorted({f'{d}: {dead[d]}' for d in bad})) + ('' if get(c,'TEL') else '; no phone')))
        found += [('chapters', k, n, 'matches ' + n) for k, n in hits]; found = sorted((f for f in found if f[0] in S), key=lambda f: (S.index(f[0]), f[1]))
        if not found: continue
        f = found[0]; n = parts(one(c,'N'), 5); keep = ['protected'] if norm(full(c)) in prot or norm(n[0]) in sur and n[0] else []
        if any(r.search(NOT_EXEC.sub('', t)) for t in texts(c,'TITLE') for r in titles): keep.append(EXEC)
        if any(d in per for d in ds): keep.append('has personal email')
        rows.append(((S.index(f[0]), f[1], norm(full(c))), [f[2]] + details(c)[:1] + [f[3], '; '.join(keep), ', '.join(x[2] for x in found[1:])] + details(c)[1:] + [cid(c)]))
    rows.sort(key=lambda r: r[0]); rows_out(a.out + '/candidates.csv', ['Delete?','No.','Chapter','Name','Why listed','Reasons to keep','Also matches'] + DETAIL[1:] + ['ID'], [['', i] + r[1] for i, r in enumerate(rows, 1)])
    print(f'{len(rows)} of {len(cards)} contacts listed:', dict(C.Counter(r[1][0] for r in rows)))
    for ch in cfg['chapters']:
        if ch['name'] not in {r[1][0] for r in rows} and not any(ch['name'] in r[1][4] for r in rows): print('No contact mentions', ch['name'])
def prune(a, cfg):
    cards = parse(a.files[0]); marked = set(); known = C.Counter(map(cid, cards))
    for r in rows_in(a.out + '/candidates.csv'):
        d = r['Delete?'].lower()
        if d not in ('','n','no','keep','y','yes','x'): sys.exit(f"No. {r['No.']}: do not understand Delete? = {d!r}")
        if not known[r['ID']]: sys.exit(f"No. {r['No.']}: {r['Name']} is not in {a.files[0]}; was candidates.csv made from another file?")
        if d in ('y','yes','x'):
            why = [w for w in ('protected', EXEC) if w in r['Reasons to keep']]
            if why: print(f"NOTE: marked for deletion: {r['Name']} ({', '.join(why)})")
            marked.add(r['ID'])
    gone = [c for c in cards if cid(c) in marked]; save([c for c in cards if cid(c) not in marked], a.out + '/final.vcf', len(cards)-len(gone)); save(gone, a.out + '/removed-prune.vcf', len(gone))

def compare(a, cfg):
    base = parse(a.files[0]); nms = C.defaultdict(list); ix = C.defaultdict(list)
    for i, c in enumerate(base):
        for k in {name(c), norm(full(c))} - {''}: nms[k].append(i)
        for v in evidence(c): ix[v].append(i)
    for f in a.files[1:]:
        cards = parse(f); new = []; diff = []
        for c in cards:
            if blank(c): continue
            near = {i for k in {name(c), norm(full(c))} for i in nms.get(k, [])} | {i for v in evidence(c) for i in ix.get(v, [])}
            if not near: new.append(c); continue
            m = min((missing(c, base[i]) for i in near), key=len)
            if m: diff.append((full(c), m))
        print(f'{f}: {len(cards)} cards, {len(new)} not in base, {len(diff)} with details base lacks')
        for c in new: print('  NEW ', full(c), '|', ', '.join(sorted(evidence(c))))
        for n, m in diff: print('  MORE', n, '|', '; '.join(f'{p}: {v[:60]}' for p, v in m))
def same_list(a, cfg):
    A, B = map(parse, a.files); nm = lambda c: norm(full(c)); ca, cb = C.Counter(map(nm, A)), C.Counter(map(nm, B)); show = {nm(c): full(c) for c in A + B}
    keep = lambda m: [x for x in m if not x[0].startswith(('X-','CATEGORIES','REV','UID','PRODID')) or x[0] in ('X-ABRELATEDNAMES','X-ABDATE')]   # skip fields Apple adds itself
    print(f'{len(A)} cards | {len(B)} cards')
    for t, d in (('only in the first ', ca - cb), ('only in the second', cb - ca)):
        for n, q in sorted(d.items()): print(f'  {t}: {q} x {show[n]}')
    diff = 0
    for t, S, D in (('second lacks', A, B), ('first lacks ', B, A)):
        by = C.defaultdict(list); [by[nm(c)].append(c) for c in D]
        for c in S:
            m = min((keep(missing(c, y)) for y in by[nm(c)]), key=len, default=[])
            if m: diff += 1; print(f'  {t}: {full(c)} |', '; '.join(f'{k}: {v[:60]}' for k, v in m))
    if ca != cb or diff: sys.exit('DIFFERENT')
    print('MATCH (photos not compared)')
def split(a, cfg):
    cards = [[x for x in c if x['p'] != 'CATEGORIES' or x['v'] != 'card'] for c in parse(a.files[0])];  # Apple stamps CATEGORIES:card on every card
    d = a.out + '/google-import'
    if os.path.isdir(d) and os.listdir(d): sys.exit(f'{d} already has files; move them first')
    os.makedirs(d, exist_ok=True); chunks = [cards[:10]] ; cur = []; size = 0; test = d + '/00 test (10 contacts).vcf'; write(chunks[0], test); chunks = []
    for c in cards:
        n = sum(len(x['v'])*1.03 + 60 for x in c)
        if cur and (len(cur) >= cfg['split_max_cards'] or size + n > cfg['split_max_mb']*1e6): chunks.append(cur); cur = []; size = 0
        cur.append(c); size += n
    if cur: chunks.append(cur)
    total = 0
    for i, ch in enumerate(chunks, 1): p = f'{d}/{i:02d} ({len(ch)} contacts).vcf'; write(ch, p); total += len(parse(p)); print(f'{os.path.basename(p)}: {os.path.getsize(p)/1e6:.1f} MB, running total {total}')
    if total != len(cards): sys.exit('STOPPED: the chunks do not add up')
def plan(a, cfg):
    live = parse(a.files[0]); uid = [UIDS[id(c)] for c in live]; rm = parse(a.files[1])
    if not all(uid) or len(set(uid)) != len(uid): sys.exit('The live file must come from "live.js backup", which records an ID for every card')
    sig = lambda c: (norm(full(c)), tuple(sorted(evidence(c)))); L = C.defaultdict(list); R = C.Counter(map(sig, rm)); dele = []; bad = []
    for u, c in zip(uid, live): L[sig(c)].append(u)
    for s, n in R.items():
        if len(L[s]) == n: dele += L[s]
        else: bad.append((s[0], f'{n} to remove', f'{len(L[s])} live'))
    json.dump({'delete': sorted(dele), 'keep': sorted(set(uid)-set(dele))}, open(a.out + '/delete-plan.json','w'))
    print(f'live {len(live)}, to delete {len(dele)}, expected afterwards {len(live)-len(dele)}'); [print('  NOT MATCHED, left alone:', *b) for b in bad]

# ---------- settings ----------
EXEC = 'founder or executive'; NOT_EXEC = re.compile(r'\b(product|process|data) owner\b|\b(assistant|ea) to\b.*', re.I)   # look like executive titles but are not
DEFAULTS = dict(protect_names=[], protect_surnames=[], keep_titles='founder, cofounder, owner, chief * officer, ceo, cfo, coo, cto, cio, ciso, cmo, cpo, cro, cso, chro, president, vp, svp, evp'.split(', '), personal_domains='gmail.com googlemail.com yahoo.com yahoo.ca hotmail.com outlook.com live.com icloud.com me.com mac.com aol.com msn.com proton.me protonmail.com'.split(),
                candidate_sections=['companies','dead_domains','chapters'], merge_covered_cards=True, conflicts_to_note=True, switchboard_threshold=4, split_max_cards=200, split_max_mb=2)
def items(v): return [x for x in (x.strip(' \t"\'“”‘’') for x in re.split(r'[,\n]', v)) if x]
def word(w): return re.compile(r'(?<!\w)' + r'\s+'.join(map(re.escape, w.rstrip('*').split())).replace(r'\s+\*\s+', r'\s+(?:\S+\s+){0,4}') + ('' if w.endswith('*') else r'(?!\w)'), re.I)
def settings(path):
    cfg = dict(DEFAULTS, chapters=[]); NAME = 'my-contacts-config'; assets = os.path.normpath(os.path.dirname(os.path.abspath(__file__)) + '/../assets') + '/'
    path = path or next((p + NAME + ext for p in ('', assets) for ext in ('.txt', '.json') if os.path.exists(p + NAME + ext)), None)
    if not path: return cfg
    path = os.path.abspath(path); print('Settings:', path)
    if path.endswith('.json'): sys.exit(f'{path} is in an older format. Copy its settings into {NAME}.txt; see assets/config.example.txt')
    ini = configparser.ConfigParser(interpolation=None, default_section='\0', inline_comment_prefixes=('#',), empty_lines_in_values=False)
    try: ini.read_string(open(path, encoding='utf-8-sig').read(), path)
    except (configparser.Error, UnicodeDecodeError) as e: sys.exit(f'Cannot read the settings: {e}\nCheck that the file is saved as plain text, starts with a [section] line, and uses each section name once')
    for s in ini.sections():
        o = {k.replace(' ', '_').replace('-', '_'): v for k, v in ini[s].items()}; ok = DEFAULTS if s.strip().lower() == 'settings' else ('words', 'domains', 'pattern')
        for k in o:
            if k not in ok: sys.exit(f"[{s}] has an unknown line {k.replace('_', ' ')!r}. Use: {', '.join(ok).replace('_', ' ')}")
        if ok is DEFAULTS:
            for k, v in o.items():
                old = DEFAULTS[k]; say = k.replace('_', ' ')
                if isinstance(old, bool):
                    if v.lower() not in ('yes', 'no'): sys.exit(f'[{s}] {say}: write yes or no, not {v!r}')
                    cfg[k] = v.lower() == 'yes'
                elif isinstance(old, int):
                    if not re.fullmatch(r'\d*\.?\d+', v) or float(v) <= 0: sys.exit(f'[{s}] {say}: write a number above 0, not {v!r}')
                    cfg[k] = float(v)
                elif k == 'personal_domains': cfg[k] = old + [x.lower().lstrip('@') for x in items(v)]
                elif k == 'candidate_sections':
                    cfg[k] = [x.lower().replace(' ', '_') for x in items(v)]
                    if set(cfg[k]) - set(old): sys.exit(f"[{s}] {say}: choose from {', '.join(old).replace('_', ' ')}")
                else: cfg[k] = items(v)
            continue
        ch = dict(name=s.strip(), domains=[x.lower().lstrip('@') for x in items(o.get('domains', ''))], find=[word(w) for w in items(o.get('words', '')) if w.strip('* ')])
        if o.get('pattern'):
            try: ch['find'].append(re.compile(o['pattern'], re.I))
            except re.error as e: sys.exit(f"[{s}] pattern {o['pattern']!r} is not a valid regular expression: {e}")
        if not ch['domains'] and not ch['find']: sys.exit(f'[{s}] needs at least one of: words, domains, pattern')
        cfg['chapters'].append(ch)
    return cfg

def main():
    cmds = dict(build=(build,1,1), decide=(decide,0,0), domains=(domains,1,1), candidates=(candidates,1,1), prune=(prune,1,1), compare=(compare,2,99), match=(same_list,2,2), split=(split,1,1), plan=(plan,2,2))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('command', choices=cmds); p.add_argument('paths', nargs='+'); p.add_argument('--config'); p.add_argument('--offline', action='store_true'); a = p.parse_args()
    cfg = settings(a.config)
    fn, lo, hi = cmds[a.command]; a.out, a.files = (None, a.paths) if a.command in ('compare','match') else (a.paths[0], a.paths[1:])
    if not lo <= len(a.files) <= hi: p.error(f'{a.command}: wrong number of files')
    if a.out == '-' and a.command != 'domains': p.error('only domains can run without an output folder')
    if a.out and a.out != '-': os.makedirs(a.out, exist_ok=True)
    fn(a, cfg)
if __name__ == '__main__': main()
