# Feature map

Edit in `C:\Align` on `main`. Line endings are mixed and kept as they are (`.gitattributes`).
Opened by `Launch Align.bat` -> `Organization/Start-Align.cmd` -> `Organization/align_org.py`.

| Feature | Files | Grep for |
|---|---|---|
| Main window: home, requests, decisions, activity | `Organization/align_org.py` | `class UI`, `build_home`, `load_home`, `overview`, `switch` |
| Add a project | `Organization/align_org.py` | `new`, `browse`, `create` |
| Requests and routing between Claude and GPT, history database | `Organization/organization.py` | `class Office`, `request`, `route`, `prompt`, `accept`, `tick` |
| Hand out work: worktree copy, review, approve, undo | `Organization/work.py` | `class Crew`, `pipeline`, `review`, `approve`, `undo`, `land` |
| Hand-out form and approval page | `Organization/work_ui.py` | `start`, `class Page`, `split_diff` |
| Running Claude and Codex, the fence, reading their output | `Organization/agents_local.py` | `exe`, `command`, `fence`, `parse`, `run`, `stop` |
| Temp folders inside a fenced check | `Organization/fence/sitecustomize.py` | `mkdir` |
| Message GPT from a Claude session | `Organization/ask_gpt.py` | `main`, `give_up`, `kept`, `keep` |
| All projects list, from handoff notes | `Organization/notes.py` | `load`, `classify`, `follow`, `folders` |
| Session-start hook and global rules | `setup/` | `hooks_handoff.sh`, `settings-hook.json`, `claude-rules.md` |

Checks: `Organization/check.py` (window, requests, messaging, notes) and `Organization/check_work.py` (handed-out work; takes
test names as arguments). `Organization/probe.py` is a small manual probe that uses the real AIs.
`old-version/organization.py` is the first version, used only by `migration_test` in `check.py`.
