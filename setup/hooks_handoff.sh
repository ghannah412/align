#!/usr/bin/env bash
input=$(cat 2>/dev/null)
get() { printf '%s' "$input" | sed -n "s/.*\"$1\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p" | head -1; }
cwd=$(get cwd); [ -n "$cwd" ] || cwd="$PWD"
cwd=$(printf '%s' "$cwd" | sed 's/\\\\/\//g; s/\\/\//g; s/\/*$//')
project=$(basename "$cwd"); d="$HOME/.claude/handoffs"; mkdir -p "$d"; f="$d/$project.md"
found=no; [ -f "$f" ] && found=yes
echo "$(date '+%Y-%m-%d %H:%M:%S'),$(get source),$(get session_id),$cwd,$project,$found" >> "$d/_hook.log"
[ -f "$f" ] && cat "$f"
exit 0
