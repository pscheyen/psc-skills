# psc-skills

Skills for [Claude Code](https://claude.com/claude-code).

## contacts-cleanup

Cleans up an address book from Apple Contacts, iCloud or Google Contacts exports. It merges duplicates, lists uncertain matches for you to decide, finds old contacts to remove, and helps you replace the live list safely.

**You need:** Claude Code and Python 3.9 or later. The live Apple Contacts steps need a Mac.

**Install**

1. Choose **Code > Download ZIP** on this page and unzip it.
2. Move the `contacts-cleanup` folder into `~/.claude/skills/` (create that folder if it doesn't exist).
3. Export your contacts as one .vcf file per account, start Claude Code in that folder, and say "clean up my contacts".

**Customize:** copy [`config.example.json`](contacts-cleanup/assets/config.example.json) next to your exports and edit it, or ask Claude to fill it in. [`SKILL.md`](contacts-cleanup/SKILL.md) explains each setting.

**Before you start**

- Back up first. This skill can delete live contacts, though only after a dry run and your approval.
- The scripts run on your computer, but Claude reads parts of your files, so some contact details are sent to Anthropic.
- Keep your contact files out of any public repository.

**Test:** `python3 contacts-cleanup/scripts/test_contacts.py` uses invented contacts and never touches your real ones.

## License

[MIT](LICENSE)
