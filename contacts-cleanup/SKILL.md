---
name: contacts-cleanup
description: Clean up an address book from Apple Contacts (read directly on a Mac, no export needed), or from iCloud or Google Contacts exports - merge duplicates across accounts, review uncertain matches, find old contacts to delete, and safely replace the live list. Use whenever the user mentions duplicate contacts, a messy or outdated address book, merging iCloud and Google contacts, .vcf/vCard/.abbu exports, pruning old contacts, or splitting a vCard for Google import, even if they don't ask for a "cleanup".
compatibility: Python 3.9+. Live Apple Contacts steps need macOS. Dead-domain check needs dig.
---

# Contacts cleanup

Contacts go in, the user makes the decisions, and one clean file comes out. The scripts do the mechanical work and stop rather than lose data. Your job is to run them, explain the choices and protect the live address book.

`S` below is this skill's `scripts` folder. `OUT` is a new dated folder in the user's working folder, beside any exports.

## Principles

- **Originals are read-only.** Work in `OUT`.
- **Merge only on proof:** the same name plus a shared email or phone, or a card that adds nothing. Couples share emails, coworkers share switchboards, and namesakes exist, so everything else goes to the user.
- **Prune before importing.** One clean import is safer and faster than deleting hundreds of live cards afterwards.
- **Contacts are other people's private data.** Don't publish or upload the files. Report counts and only the names needed for a decision. The dead-domain check sends domain names, never addresses, to public DNS; `--offline` skips it.
- **Check counts at every step.** If a number is off, stop and explain it before continuing.
- **For iCloud contacts, icloud.com is the reference.** The Contacts window, the scripting API behind `live.js`, and iCloud can each show a different list for a while. A deletion that `live.js` reports as finished may not have reached iCloud, and those cards can come back. Don't call a live change finished until icloud.com agrees.

## 1. Get the contacts

**On a Mac, read Apple Contacts directly.** Don't ask for an export first:

```
mkdir -p OUT
osascript -l JavaScript S/live.js count
osascript -l JavaScript S/live.js backup OUT/live-start.vcf
```

macOS may ask the user to let the terminal control Contacts. Tell them before you run it. These commands change nothing. Check the count against the total the user sees under All Contacts, and that the backup reports the same number. Then use `OUT/live-start.vcf` as the input to `build`, and as the original in `compare`.

The direct read puts all cards in one file and doesn't record which account each came from. Ask which accounts are switched on in Contacts, and use **.vcf exports** instead of, or as well as, the direct read when:

- **One account should win conflicts.** Get one export per account, and leave out the direct read so cards aren't counted twice.
- **An account isn't on this Mac**, such as Google contacts that aren't synced. Export just that account and pass it to `build` after the live file.
- **There's no Mac**, or the user declines the prompt.

To export one account from Apple Contacts: select its "All ..." list, Cmd+A, File > Export > Export vCard. An export of one account leaves out people who are only in another. For Google, export as vCard from Google Contacts.

Before anything is deleted, also suggest a Contacts Archive (.abbu) as a second backup. The scripts don't read it.

Ask where the final list will live. If two accounts stay switched on, duplicates return.

## 2. Customize

Copy `assets/config.example.json` into the working folder, or reuse the user's saved config. Keep personal settings out of this skill folder so it can be shared.

| Setting | Purpose |
|---|---|
| `chapters` | Past jobs, schools, teams: `name` plus a `match` regex tested on name, company, title, email domain and note. Order is most to least likely to be stale. |
| `candidate_sections` | Which of `companies`, `dead_domains`, `chapters` to list, in order |
| `protect_names`, `protect_surnames` | Flagged in the candidate list so they aren't deleted by accident |
| `personal_domains` | Email domains that suggest a friend, not just a work contact |
| `merge_covered_cards` | Merge same-name cards when one adds nothing |
| `conflicts_to_note` | Keep the losing job title, company, etc. in the note. When false, the no-loss check is off. |
| `switchboard_threshold` | A phone on more cards than this is treated as an office line |
| `split_max_cards`, `split_max_mb` | Chunk size for Google |

## 3. Merge

```
python3 S/contacts.py build OUT OUT/live-start.vcf --config CONFIG        # direct read
python3 S/contacts.py build OUT preferred.vcf other.vcf --config CONFIG    # exports; the first file wins conflicts
```

Writes `merged.vcf`, `merge-log.csv`, `review.csv` and `other-photos/` (a contact holds one photo; different ones are saved here).

## 4. Review uncertain matches

The user fills `review.csv`: **Decision** is `merge`, `delete` or `keep` on each row (blank = keep); **New name** is optional. They can also answer in chat by group number. If so, fill in the CSV yourself, checking each answer against the actual group. Point out anything that looks like a slip, such as a spelling that disagrees with the email address. Then:

```
python3 S/contacts.py decide OUT --config CONFIG
```

`decide` handles merge, delete and rename. For anything finer, such as dropping one old email, edit the card after the import.

## 5. Prune old contacts

Ask which chapters of life are most out of date, add them to the config, then:

```
python3 S/contacts.py candidates OUT OUT/decided.vcf --config CONFIG
```

The user marks `y` in **Delete?** in `candidates.csv`. They must save as CSV: Numbers needs File > Export To > CSV, and Excel "CSV UTF-8". Creation dates are unreliable after a re-sync, so don't use them as a sign of age. A dead domain means the email is stale, not necessarily the person.

Show the count per section, plus any protected names marked, and get a yes. Then:

```
python3 S/contacts.py prune OUT OUT/decided.vcf
```

## 6. Verify

```
swift S/applecheck.swift OUT/final.vcf
python3 S/contacts.py compare OUT/final.vcf ORIGINAL.vcf...
```

`applecheck` must say OK: Apple's reader can silently skip cards that look fine to other parsers. Everything `compare` reports should trace back to a decision.

## 7. Replace Apple contacts

The user does this in the Contacts app. Look up Apple's current menu names first; they change.

1. Back up the live list: `osascript -l JavaScript S/live.js backup OUT/live-before.vcf`
2. Turn off Contacts for every other account on **every** Mac, iPhone and iPad. Don't remove the accounts.
3. Select All iCloud, check the count, then select all and delete. Wait until **icloud.com/contacts shows none** and the other devices are empty too, because old cards that haven't been cleared can come back.
4. Import `final.vcf` once.
5. Run `live.js count` right away **and again about 10 minutes later**. A higher second count means old cards came back; compare before doing anything.
6. Confirm on icloud.com (next section).

### Confirm on icloud.com

Do this after every import or live deletion, and before making Google files.

1. The user notes the total on icloud.com/contacts, then selects all contacts there and exports a vCard. Look up Apple's current steps first. They shouldn't open the file, because that can import it.
2. Take a fresh `live.js backup` and compare the two lists:

```
python3 S/contacts.py match OUT/live-now.vcf ICLOUD-EXPORT.vcf
```

3. `MATCH` means done. Otherwise name the differences. Totals alone hide them: a card can be missing while an old copy of another is back.
4. If the Mac is missing cards that iCloud still has, wait, reopen Contacts and check again. If they're still missing, don't just import them on the Mac: that adds second copies in iCloud. For a few cards, the user can do this instead:
   1. On icloud.com, export only the missing cards. Check that the file has every one of them, and note any photos to add back later.
   2. Delete every copy of those cards on icloud.com.
   3. Wait until icloud.com and the Mac show the same lower total.
   4. Import the exported cards once, on the Mac.
   5. Check that both totals rise by the same number, then export and match again.
5. If iCloud still holds cards that should be gone, have the user delete them **on icloud.com**, keeping the fuller copy of each pair, then export and match again.

The iCloud export may leave out photos, so never import the full export or use it as a backup. The few cards in step 4 are the only exception. A small card with only the user's name and Apple email may reappear after My Card is unset or merged. Set My Card on the full card, and delete the small one last.

A .vcf doesn't carry lists, My Card or pronouns. Record list members beforehand.

### Deleting from live contacts later

Only if needed, and only after the user approves the exact count. For a handful of iCloud cards, deleting them on icloud.com is more reliable. For more:

```
osascript -l JavaScript S/live.js backup OUT/live-now.vcf
python3 S/contacts.py plan OUT OUT/live-now.vcf REMOVE.vcf
osascript -l JavaScript S/live.js delete OUT/delete-plan.json          # dry run
osascript -l JavaScript S/live.js delete OUT/delete-plan.json --yes    # repeat until left is 0
```

Budget about one second per card. **Don't speed this up with a bulk query.** `app.delete(people.whose(...))` re-evaluates as cards disappear and has deleted contacts that weren't selected. If the helper prints STOPPED, stop. To recover, take the missing cards from the backup.

`left: 0` only describes this Mac. Finish with **Confirm on icloud.com**.

## 8. Replace Google contacts

Do this after the user is happy with Apple and `match` agrees with iCloud, from a fresh live backup so it includes their last edits and photos:

```
python3 S/contacts.py split OUT OUT/live-final.vcf --config CONFIG
```

The user imports `00 test` first and checks names, notes and photos. Then they export Google as a backup, delete the old contacts (the test ones too), and import the numbered files one at a time, checking the running total. Check Google's current import limits and Trash retention before quoting them. Leave Google Contacts off on Apple devices.

## Limits

- vCard 3.0 only. Phone matching assumes North American numbers when dropping a leading 1.
- Matching doesn't know nicknames: Bob and Robert meet only through a shared email or phone.

After changing a script, run `python3 S/test_contacts.py`. It uses invented contacts and never touches live ones.
