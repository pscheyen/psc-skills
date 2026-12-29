---
name: contacts-cleanup
description: Apple or Google contacts - summarize the email domains in them, find domains tied to old jobs, answer questions about them, merge duplicates, find old contacts to delete, and safely replace the live list. Use whenever the user asks anything about "my contacts" or their address book as a whole, such as a summary, count or list of email domains or companies, or for help finding domains associated with old jobs, employers, clients, engagements, schools or other past chapters, and for duplicates, a messy or outdated list, .vcf/vCard contact files, or pruning, even if they don't ask for a "cleanup". Use it before searching folders for contact files, because it asks which contacts they mean.
compatibility: Python 3.9+. The Apple path needs macOS. Dead-domain check needs dig.
---

# Contacts cleanup

**Each run cleans one address book: Apple or Google.** It doesn't combine the two. Contacts go in, the user makes the decisions, and one clean file comes out. The scripts do the mechanical work and stop rather than lose data. Your job is to run them, explain the choices and protect the live address book.

`S` below is this skill's `scripts` folder. `OUT` is a new dated folder in the user's working folder.

## Principles

- **Originals are read-only.** Work in `OUT`.
- **Merge only on proof:** the same name plus a shared email or phone, or a card that adds nothing. Couples share emails, coworkers share switchboards, and namesakes exist, so everything else goes to the user.
- **Prune before importing.** One clean import is safer and faster than deleting hundreds of live cards afterwards.
- **Contacts are other people's private data.** Don't publish or upload the files. Report counts and only the names needed for a decision. The dead-domain check sends domain names, never addresses, to public DNS; `--offline` skips it.
- **Check counts at every step.** If a number is off, stop and explain it before continuing.
- **Apple path: icloud.com is the reference.** The Contacts window, the scripting API behind `live.js`, and iCloud can each show a different list for a while. A deletion that `live.js` reports as finished may not have reached iCloud, and those cards can come back. Don't call a live change finished until icloud.com agrees.

## Quick questions, such as a summary of email domains

When the user only wants to know something about their contacts, don't start the full cleanup. Nothing here changes a contact.

**Ask "Apple or Google?" first**, unless they said which. Do this before looking for files. Contact files already in the folder may be old backups, so don't pick one of those for them.

- **Apple:** tell the user macOS may ask to let the terminal control Contacts. The read includes every account switched on in Contacts, so say so. They don't need to turn any off.
- **Google:** ask for a vCard export from Google Contacts, or whether to use one they already have, giving its date.

**Email domains.** This reads only names, companies and email addresses, and writes no files. Don't make a backup or an output folder:

```
osascript -l JavaScript S/live.js emails | python3 S/contacts.py domains - -    # Apple
python3 S/contacts.py domains - FILE.vcf                                       # Google
```

Give the totals and the most common domains. Then offer two things: the full list as a spreadsheet (the same command with a folder in place of the first `-`), and adding old domains to their settings (see step 5 for what to watch for).

**Finding domains from old jobs, engagements or other chapters.** Ask Apple or Google as above. If their settings file has no chapters and they haven't named any, ask in the same message which jobs, schools or engagements are behind them. Then:

1. Run the same domains command. If it prints a `Settings:` line, domains already in a chapter show its name in brackets, so leave those out of your suggestions.
2. Group the rest by the chapter they seem to belong to, using the company names, with a contact count for each. Say why each one fits. Domain names alone rarely show who was a supplier or client of which job, so list the common ones you can't place and ask about them. Don't guess.
3. When the user confirms, add them to the right sections of their settings, with `[Misc]` for old domains that fit no chapter. Show the change. Say that this only puts people up for review in a later cleanup and deletes nobody.

**Counts:** `live.js count` is enough for Apple.

**Anything that needs whole cards**, such as how many duplicates there are: work in a temporary folder (`OUT=$(mktemp -d)`), call it a temporary copy rather than a backup, and delete that folder afterwards.

For the full cleanup, start here:

## 1. Choose Apple or Google, and get the contacts

If the user hasn't said, ask: **Apple or Google?** Follow only that path. If they have both, they pick the one they'll keep using. Don't pass contacts from one to the other. `START.vcf` below is the file this step produces.

### Apple (needs a Mac)

1. Ask which accounts are switched on in Contacts. The direct read takes in every one of them, plus anything under On My Mac, and can't tell them apart. The user turns off Contacts for every account except iCloud, on every Mac, iPhone and iPad, because the replacement will be saved to iCloud. They shouldn't remove the accounts. If there are cards under On My Mac, stop and ask what they want to do with them.
2. Read the contacts. macOS may ask the user to let the terminal control Contacts, so tell them first. These commands change nothing:

```
mkdir -p OUT
osascript -l JavaScript S/live.js count
osascript -l JavaScript S/live.js backup OUT/live-start.vcf
```

3. Check that both numbers match the total under All iCloud. `OUT/live-start.vcf` is `START.vcf`.

### Google

1. In Google Contacts on a computer, the user selects all contacts and exports them twice: once as **vCard** (this is `START.vcf`) and once as **Google CSV**, which is the backup Google recommends. Look up Google's current steps first.
2. Check that the number of cards `build` reports matches the total in Google Contacts.
3. Ask whether they use labels. A vCard may not carry them; the CSV keeps a record.

## 2. Customize

The settings live in **`my-contacts-config.txt`**, a plain text file that people can edit by hand or have you fill in. `assets/config.example.txt` shows the format. When the user describes their past in plain words, write the file for them, keep any notes already in it, and show what you understood before using it. It can go in either place, and the script finds it there and prints which one it used:

1. **The working folder** (default). Run the commands from that folder. This one wins if both exist.
2. **This skill's `assets` folder**, to reuse it from any folder. Replacing the skill with a newer version deletes it, so keep a copy. Leave it out when sharing the skill, because it names past employers and contacts.

For a file anywhere else, add `--config FILE`.

Each past job, school or team is a `[section]` with at least one of these lines. Order the sections from most to least likely to be stale, with `[Misc]` last for old contacts that belong to none.

| Line | Finds |
|---|---|
| `words` | Whole words in the name, company, title, email domain and note, separated by commas. `acme*` also finds longer words. |
| `domains` | Email domains, including their subdomains. Good for a job's suppliers and customers. |
| `pattern` | One Python-style regex (regular expression), for cases the others can't cover. Optional: users who know regex can write their own; for anyone else, write it for them. |

The optional `[Settings]` section:

| Line | Purpose |
|---|---|
| `protect names`, `protect surnames` | Flagged in the candidate list so they aren't deleted by accident |
| `keep titles` | Job titles flagged as "founder or executive", even in an old chapter. Built in: founders, owners, C-level, presidents and vice presidents. A list here replaces the built-in one; an empty one turns it off. |
| `personal domains` | More domains that suggest a friend, not just a work contact. Added to the built-in list. |
| `candidate sections` | Which of `companies`, `dead domains`, `chapters` to list, in order |
| `merge covered cards` | `yes` or `no`: merge same-name cards when one adds nothing |
| `conflicts to note` | `yes` or `no`: keep the losing job title, company, etc. in the note. With `no`, the no-loss check is off. |
| `switchboard threshold` | A phone on more cards than this is treated as an office line |
| `split max cards`, `split max mb` | Chunk size for Google import files |

## 3. Merge

```
python3 S/contacts.py build OUT START.vcf
```

When two merged cards disagree, the one that comes first in the file wins and the other value goes in the note. Writes `merged.vcf`, `merge-log.csv`, `review.csv` and `other-photos/` (a contact holds one photo; different ones are saved here).

## 4. Review uncertain matches

The user fills `review.csv`: **Decision** is `merge`, `delete` or `keep` on each row (blank = keep); **New name** is optional. They can also answer in chat by group number. If so, fill in the CSV yourself, checking each answer against the actual group. Point out anything that looks like a slip, such as a spelling that disagrees with the email address. Then:

```
python3 S/contacts.py decide OUT
```

`decide` handles merge, delete and rename. For anything finer, such as dropping one old email, edit the card after the import.

## 5. Prune old contacts

Ask which chapters of life are most out of date, and add them to the settings. Then list the email domains, so the user can spot old suppliers, customers and one-off contacts:

```
python3 S/contacts.py domains OUT OUT/decided.vcf
```

Show the most common domains that aren't in a chapter yet. The user names the old ones in chat, or types a chapter name or `Misc` in the **Chapter** column of `domains.csv`. Add those to that section's `domains` in the settings yourself. Listing a domain only puts its contacts up for review; it deletes nobody. Two things to watch:

- **People without that email.** Someone may have only the company name on their card, and contacts with no email aren't in this list at all. For a company that's entirely in the past, add its name to `words` too.
- **Internet providers.** Domains such as rogers.com or comcast.net can be personal addresses. Don't suggest them as old employers without checking the examples. If the user confirms, add them to `personal domains`.

Then:

```
python3 S/contacts.py candidates OUT OUT/decided.vcf
```

The user marks `y` in **Delete?** in `candidates.csv`. They must save as CSV: Numbers needs File > Export To > CSV, and Excel "CSV UTF-8". Creation dates are unreliable after a re-sync, so don't use them as a sign of age. A dead domain means the email is stale, not necessarily the person.

The **Reasons to keep** column flags protected names, founders and executives, and people with a personal email. Being in an old chapter doesn't outweigh it. The **ID** column at the far right links each row to its contact; the user can ignore it but shouldn't change it.

Show the count per chapter. Name every marked contact who is protected or a founder or executive, and get a yes. Then:

```
python3 S/contacts.py prune OUT OUT/decided.vcf
```

## 6. Verify

```
python3 S/contacts.py compare OUT/final.vcf START.vcf
swift S/applecheck.swift OUT/final.vcf        # Apple only
```

`applecheck` must say OK: Apple's reader can silently skip cards that look fine to other parsers. Everything `compare` reports should trace back to a decision.

For Apple, continue with step 7. For Google, go to step 8.

## 7. Replace Apple contacts

The user does this in the Contacts app. Look up Apple's current menu names first; they change.

1. Back up the live list again: `osascript -l JavaScript S/live.js backup OUT/live-before.vcf`. Run `match` on it and `START.vcf`. If they differ, the user changed contacts during the cleanup; redo those edits after the import. Also suggest File > Export > Contacts Archive as a second backup.
2. Check that every other account's contacts are still off on **every** Mac, iPhone and iPad.
3. Select All iCloud, check the count, then select all and delete. Wait until **icloud.com/contacts shows none** and the other devices are empty too, because old cards that haven't been cleared can come back.
4. Import `final.vcf` once.
5. Run `live.js count` right away **and again about 10 minutes later**. A higher second count means old cards came back; compare before doing anything.
6. Confirm on icloud.com (next section).

### Confirm on icloud.com

Do this after every import or live deletion.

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

```
python3 S/contacts.py split OUT OUT/final.vcf
```

Check Google's current help for import limits, Trash retention and "Undo changes" before quoting them. Then the user, on contacts.google.com:

1. Turns off Google Contacts syncing on phones and computers until this is finished.
2. Exports again if they've changed anything since `START.vcf` was made, and redoes those edits after the import.
3. Imports `00 test` and checks names, notes and photos on those contacts.
4. Selects all contacts, checks the count, and deletes them, the test ones included.
5. Imports the numbered files one at a time, checking the running total that `split` printed.
6. Waits about 10 minutes and checks the total again, then turns syncing back on for the devices that use Google and checks once more.
7. Exports a fresh vCard and runs `python3 S/contacts.py match OUT/final.vcf NEW-EXPORT.vcf`. Google may reformat some details, so look at each difference before calling it a loss.

There is no live helper for Google: the user makes every change there.

## Limits

- One address book per run. It doesn't merge Apple and Google contacts or copy one to the other.
- vCard 3.0 only. Phone matching assumes North American numbers when dropping a leading 1.
- Matching doesn't know nicknames: Bob and Robert meet only through a shared email or phone.

After changing a script, run `python3 S/test_contacts.py`. It uses invented contacts and never touches live ones.
