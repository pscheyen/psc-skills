# psc-skills

Skills for [Claude Code](https://claude.com/claude-code).

## contacts-cleanup

Cleans up one address book: Apple Contacts or Google Contacts. It merges duplicates, lists uncertain matches for you to decide, finds old contacts to remove, and helps you replace the live list safely.

**You need:** Claude Code and Python 3.9 or later. Cleaning Apple Contacts also needs a Mac.

**Install**

1. Choose **Code > Download ZIP** on this page and unzip it.
2. Move the `contacts-cleanup` folder into `~/.claude/skills/` (create that folder if it doesn't exist).
3. Make an empty folder for the work, start Claude Code in it, and say "clean up my Apple contacts" or "clean up my Google contacts".

- **Apple:** the skill reads Contacts directly, so you don't need to export anything first. Allow the macOS prompt to control Contacts if it appears. The final check uses an export from icloud.com.
- **Google:** export your contacts as a vCard file and put it in the folder. You make the changes in Google Contacts yourself, with files the skill prepares.

Each run handles one address book. The skill doesn't merge Apple and Google contacts together.

**Customize**

Tell Claude in plain words, for example: "I left Acme in 2015, and Globex was a supplier there. Never suggest deleting anyone named Example." Claude shows you what it understood and saves it.

Or edit the settings yourself. Copy [`config.example.txt`](contacts-cleanup/assets/config.example.txt), name the copy **`my-contacts-config.txt`**, and open it in any text editor:

```ini
# Anything after a # is a note
[Old employer]
words = acme, acme widgets
domains = oldsupplier.example, oldcustomer.example

[Misc]
domains = never-worked-there.example

[Settings]
protect surnames = Example
```

- Each past job, school or team gets its own section. Use `[Misc]` for old contacts that don't belong to one.
- `words` finds whole words in the name, company, job title, email domain and note. Capitals don't matter. End a word with `*` to include longer ones: `acme*` also finds "acmeworks".
- `domains` finds people by the part of their email address after the @.
- `pattern` is optional, for people who know [regex](https://docs.python.org/3/howto/regex.html) (regular expressions). It takes one Python-style regex per section and searches the same places as `words`, ignoring capitals. For example, `pattern = (?<!sales\.)acme\.example` finds acme.example addresses but skips sales.acme.example. If you don't know what regex is, you can ignore it.

Founders, executives and vice presidents are flagged as people you may want to keep, even in an old chapter. You can change which job titles count.

Being listed only puts a contact up for review. Nothing is deleted unless you mark it. Not sure what to list? Ask Claude to "summarize the email domains in my contacts", or "help me find domains associated with old jobs".

**Where to put the file**

- **Your working folder.** Best for most people. If you have both, this one is used.
- **`~/.claude/skills/contacts-cleanup/assets/`**, to use the same settings from any folder. Keep a copy elsewhere, because replacing the skill with a newer version deletes it. Take it out before you share the skill.

[`SKILL.md`](contacts-cleanup/SKILL.md) lists the less common settings.

**Before you start**

- Back up first. This skill can delete live contacts, though only after a dry run and your approval.
- The scripts run on your computer, but Claude reads parts of your files, so some contact details are sent to Anthropic.
- Keep your contact files out of any public repository.

**Test:** `python3 contacts-cleanup/scripts/test_contacts.py` uses invented contacts and never touches your real ones.

## License

[MIT](LICENSE)
