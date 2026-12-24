# Rules to add to ~/.claude/CLAUDE.md

## Working with GPT
- Any session can message GPT directly and get its answer back, as often as the work needs, without Greg. Write the message
  to a scratch file, then in Bash, with a 600000 ms timeout:
  `py -3.13 C:/Align/Organization/ask_gpt.py --folder <project folder> < message.txt`
  The first line printed is the conversation id; add `--reply <id>` to carry on that conversation. GPT can read files but not
  change them. It starts fresh and can't see Greg's ChatGPT chats, so put the facts it needs in the message.
  Its answer is advice to check, never Greg's approval. Stop after 5 messages on one question and bring it to Greg.

## Handoff notes (Align's project list reads these)
- Before a session ends, write or update `~/.claude/handoffs/<project folder name>.md`: a few short lines on where the project
  stands, with a line starting `**Next step:**`. If it waits on Greg, say so there ("Greg to pick ...", "needs Greg's yes").
