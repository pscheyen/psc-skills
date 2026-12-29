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

**Customize:** copy [`config.example.json`](contacts-cleanup/assets/config.example.json) into your working folder and edit it, or ask Claude to fill it in. [`SKILL.md`](contacts-cleanup/SKILL.md) explains each setting.

**Before you start**

- Back up first. This skill can delete live contacts, though only after a dry run and your approval.
- The scripts run on your computer, but Claude reads parts of your files, so some contact details are sent to Anthropic.
- Keep your contact files out of any public repository.

**Test:** `python3 contacts-cleanup/scripts/test_contacts.py` uses invented contacts and never touches your real ones.

## License

[MIT](LICENSE)
