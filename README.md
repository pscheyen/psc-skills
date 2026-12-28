# psc-skills

Skills for [Claude Code](https://claude.com/claude-code).

## contacts-cleanup

Cleans up an address book from Apple Contacts, iCloud or Google Contacts. On a Mac it reads Apple Contacts directly, so you don't need to export anything first. It merges duplicates, lists uncertain matches for you to decide, finds old contacts to remove, and helps you replace the live list safely.

**You need:** Claude Code and Python 3.9 or later. The live Apple Contacts steps need a Mac.

**Install**

1. Choose **Code > Download ZIP** on this page and unzip it.
2. Move the `contacts-cleanup` folder into `~/.claude/skills/` (create that folder if it doesn't exist).
3. Make an empty folder for the work, start Claude Code in it, and say "clean up my contacts". Allow the macOS prompt to control Contacts if it appears.

**When you still need an export (.vcf):** you don't have a Mac, some contacts aren't synced to it (Google, for example), or you want one account to win conflicts. For that last case, export one file per account. The final check also uses an export from icloud.com.

**Customize:** copy [`config.example.json`](contacts-cleanup/assets/config.example.json) into your working folder and edit it, or ask Claude to fill it in. [`SKILL.md`](contacts-cleanup/SKILL.md) explains each setting.

**Before you start**

- Back up first. This skill can delete live contacts, though only after a dry run and your approval.
- The scripts run on your computer, but Claude reads parts of your files, so some contact details are sent to Anthropic.
- Keep your contact files out of any public repository.

**Test:** `python3 contacts-cleanup/scripts/test_contacts.py` uses invented contacts and never touches your real ones.

## License

[MIT](LICENSE)
