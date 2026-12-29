#!/usr/bin/osascript -l JavaScript
// Live Apple Contacts helper.  osascript -l JavaScript live.js count | emails | backup OUT.vcf | delete delete-plan.json [--yes]
// `emails` prints only names, companies and email addresses, for contacts.py domains. It writes no file.
// `delete` without --yes is a dry run. Each call stops after about 75 s; repeat it until "left" is 0.
ObjC.import('Foundation');
const app = Application('Contacts');
const read = p => { const s = $.NSString.stringWithContentsOfFileEncodingError(p, $.NSUTF8StringEncoding, null); if (s.isNil()) throw Error('cannot read ' + p); return ObjC.unwrap(s); };
function run(a) {
  const ids = () => app.people.id();
  if (a[0] === 'count') return JSON.stringify({ live: ids().length, lists: app.groups.name() });
  if (a[0] === 'emails') {
    const p = app.people, n = p.name(), o = p.organization(), m = p.emails.value(), esc = s => (s || '').replace(/([\\;,])/g, '\\$1').replace(/[\r\n]+/g, ' ');
    if (n.length !== o.length || n.length !== m.length) throw Error('Contacts changed while reading; run it again');
    return n.map((x, i) => ['BEGIN:VCARD', 'VERSION:3.0', 'FN:' + esc(x), 'ORG:' + esc(o[i]), ...m[i].map(e => 'EMAIL:' + esc(e)), 'END:VCARD'].join('\n')).join('\n');
  }
  if (a[0] === 'backup') {                       // one card at a time: asking for all vCards at once fails on large books
    if ($.NSFileManager.defaultManager.fileExistsAtPath(a[1])) throw Error(a[1] + ' already exists');
    const all = ids(), out = all.map(id => app.people.byId(id).vcard());
    if (out.some(v => !v || v.indexOf('BEGIN:VCARD') !== 0)) throw Error('a card could not be exported; no backup written');
    if (!$(out.join('')).writeToFileAtomicallyEncodingError(a[1], true, $.NSUTF8StringEncoding, null)) throw Error('could not write ' + a[1]);
    return JSON.stringify({ backedUp: out.length });
  }
  if (a[0] !== 'delete') throw Error('use count, emails, backup or delete');
  const plan = JSON.parse(read(a[1])), del = new Set(plan.delete), keep = new Set(plan.keep);
  let live = new Set(ids());
  const lost = () => plan.keep.filter(i => !live.has(i));
  const strangers = [...live].filter(i => !del.has(i) && !keep.has(i));
  if (lost().length || strangers.length) return 'STOPPED: Contacts changed since the backup ' + JSON.stringify({ protectedMissing: lost().length, newCards: strangers.length });
  const todo = plan.delete.filter(i => live.has(i));
  let mine = null; try { mine = app.myCard().id(); } catch (e) {}
  if (del.has(mine)) return 'STOPPED: the plan would delete My Card';
  if (a[2] !== '--yes') return JSON.stringify({ dryRun: true, wouldDelete: todo.length, wouldRemain: live.size - todo.length });
  // Delete by exact ID, one by one. Never app.delete(people.whose(...)): the query is re-evaluated as cards vanish and removes the wrong ones.
  const t0 = Date.now(); let n = 0;
  for (const id of todo) {
    if (Date.now() - t0 > 75000) break;
    app.delete(app.people.byId(id)); n++;
    if (n === 1 || n % 10 === 0) { live = new Set(ids()); if (lost().length || todo.slice(0, n).some(i => live.has(i))) { app.save(); return 'STOPPED: unexpected result ' + JSON.stringify({ deleted: n, protectedMissing: lost() }); } }
  }
  app.save(); live = new Set(ids());
  if (lost().length) return 'STOPPED: protected cards missing ' + JSON.stringify(lost());
  return JSON.stringify({ deleted: n, left: plan.delete.filter(i => live.has(i)).length, live: live.size });
}
