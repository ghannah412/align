# Align

A Windows program for working with Claude and GPT together. One hands out work, the other checks it, and you approve.
It also lets any Claude Code session message GPT and get the answer back by itself.

It uses the Claude and ChatGPT subscriptions already signed in on the computer. There are no API keys.

## Set up a computer

1. Have these installed and signed in: Python 3.13 (with Tkinter), Git for Windows, Claude Code (`~/.local/bin/claude.exe`)
   and the ChatGPT/Codex app.
2. Clone into `C:\Align`. The rules and messages point at that folder.

       git clone https://github.com/ghannah412/align.git C:\Align

3. Copy `setup/hooks_handoff.sh` to `~/.claude/hooks_handoff.sh`.
4. Merge `setup/settings-hook.json` into `~/.claude/settings.json`. Add to what is there; don't replace the file.
5. Add the text in `setup/claude-rules.md` to `~/.claude/CLAUDE.md`.
6. Run both checks below, then open `Launch Align.bat`.

If `C:\Align` already exists from the old ZIP, rename that folder first. Close Align before replacing or updating it.

## Update a computer

Close Align, then run `git pull` in `C:\Align`.

## Checks

    py -3.13 Organization/check.py
    py -3.13 Organization/check_work.py

Both use scripted AI answers, so they cost nothing. `check_work.py` needs the internet and the Codex app.

## Limits

- Windows only.
- It expects to live in `C:\Align`.
- It was built for one person, Greg. The project list decides what waits on you by looking for that name in handoff notes
  ("waiting on Greg", "Greg to pick"). To use your own name, change `GREG` and `OPEN` in `Organization/notes.py`, the
  examples in `Organization/check.py` and the wording in `setup/claude-rules.md`.

## What is not in here

- Align's history: `~/.align-console/organization.db`
- Job copies (`Work/`) and local backups (`backup-*/`)
- Handoff notes: `~/.claude/handoffs/`

Each computer keeps its own. No customer data belongs in this repo.

## Problems and ideas

Open an issue at https://github.com/ghannah412/align/issues. Say what you did, what you expected and what happened.

## License

MIT. See `LICENSE`.
