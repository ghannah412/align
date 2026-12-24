"""Reads the handoff notes Claude sessions leave per project. Never writes, never calls an AI."""
import re, time
from pathlib import Path

NOTES=Path.home()/'.claude/handoffs'
YOU,GO,OTHER,UNCLEAR,NONE='Waiting on you','Claude can carry on','Waiting on someone else','Not clear from the note','Nothing open'
GROUPS=(YOU,GO,OTHER,UNCLEAR,NONE)

# The label a note uses for its next step: "**Next step:** ...", "NEXT STEP: ..." or a "## Next step" heading.
LABEL=re.compile(r'next step(?P<extra>(?:[ \t]*\([^)\n]*\))?[^\n:.")]{0,40}):(?!\d)\**[ \t]*|^#+[ \t]*(?:\w+ )?next step(?:[ \t]*\([^)\n]*\))?[^\n:]*\n+',re.I|re.M)
END=re.compile(r'\n[ \t]*\n|\n[ \t]*#|\n[ \t]*[-*][ \t]')
GREG=re.compile(r"""\b(?:waiting\ (?:on|for)|waits?\ (?:on|for)|ask|without|needs?)\ greg\b(?!')
    |\bgreg\ (?:to|needs\ to|has\ to|must|should)\ \w+
    |\bgreg\ (?:picks|decides|answers|reviews|brings|chooses|says)\b
    |(?<!without\ )\bgreg's\ (?:\w+\ )?(?:pick|decision|answer|yes|ok|call|go-ahead|go|review|approval|input|reply|feedback|sign-off)\b""",re.I|re.X)
OPEN=re.compile(r"\bwaiting (?:on|for) greg\b(?!')|\bgreg's (?:call|pick|decision|approval|input|reply|feedback|sign-off)\b",re.I)
IDLE=re.compile(r'(?:\d\.\s*)?(?:none|nothing|no next|done)\b',re.I)
WAIT=re.compile(r"\b(?:until|waits?|waiting|once|hold)\b|\bread gpt's answer",re.I)
CLOSED=re.compile(r"\bnothing (?:is )?(?:left|open)\b|\bretired\b|don't work here|\bproject moved\b|:\s*done\b|\bfinished\b",re.I)

POINTER=re.compile(r'\bRead `?(C:[^`\n]*?HANDOFF\.md)',re.I)

def plain(s):
    return ' '.join(re.sub(r'\*\*|`|^#+\s*','',s,flags=re.M).split())

def classify(text):
    """Return (group, next step) for one note."""
    text=text.replace('\u2019',"'")
    m=LABEL.search(text)
    if not m:
        head=plain(text[:700])
        w=OPEN.search(head)
        if w:return YOU,head[max(head.rfind('. ',0,w.start())+2,0) if '. ' in head[:w.start()] else 0:][:400]
        return (NONE if CLOSED.search(head) else UNCLEAR),head[:400]
    rest=text[m.end():].lstrip()
    end=END.search(rest)
    step=plain(rest[:end.start()] if end else rest)[:900]
    if re.search(r'\bdone\b',m['extra'] or '',re.I):return NONE,step
    first=step[:260]
    if GREG.search(first):return YOU,step
    if IDLE.match(first):return (OTHER if WAIT.search(re.sub(r'^nothing (?:is )?waiting','',first,flags=re.I)) else NONE),step
    if WAIT.search(first):return OTHER,step
    return (GO if step else UNCLEAR),step

def load(f):
    """Text of a note. PowerShell 5.1 writes UTF-16, so honour its marker; anything else must be real UTF-8."""
    b=f.read_bytes()
    return b.decode('utf-16' if b[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig')

def why(e):
    return getattr(e,'strerror',None) or ('the text is damaged' if isinstance(e,UnicodeError) else str(e))

def follow(text,stamp):
    """Some notes only point at a fuller one in the project (C: only, so a missing team drive can't hang the window)."""
    m=POINTER.search(text[:900])
    if m and not LABEL.search(text):
        f=Path(m[1])
        try:return load(f),max(stamp,f.stat().st_mtime),''
        except (OSError,ValueError) as e:return text,stamp,f'It points to {m[1]}, which could not be read: {why(e)}.'
    return text,stamp,''

def folders(notes):
    """Latest folder each note's sessions ran in, from the session-start log."""
    out={}
    try:lines=(notes/'_hook.log').read_text(encoding='utf-8',errors='replace').splitlines()
    except OSError:return out
    for line in lines:
        x=line.split(',')
        if len(x)>=6:out[x[-2].lower()]=','.join(x[3:-2])
    return out

def read(notes=NOTES,now=None):
    """Return (projects, problems). A note that can't be read keeps its row, which says why."""
    now=now or time.time();where=folders(notes);out=[];bad=[]
    try:files=[f for f in notes.iterdir() if f.suffix.lower()=='.md' and not f.name.startswith('_')]
    except OSError as e:return [],[f'{notes}: {why(e)}']
    for f in files:
        text,stamp,problem='',now,''
        try:
            stamp=f.stat().st_mtime
            text,stamp,problem=follow(load(f),stamp)
        except (OSError,ValueError) as e:problem=f'This note could not be read: {why(e)}.'
        folder=where.get(f.stem.lower(),'')
        side=re.search(r'/([^/]+)/\.claude/worktrees/',folder)
        name=f.stem.replace('_',' ')
        if side:name=side[1].replace('_',' ')+' / '+re.sub(r'-[0-9a-f]{6}$','',name)
        elif name.startswith('scratch-'):name='No project: '+name[8:]
        group,step=classify(text)
        if problem:bad.append(f.name);group=UNCLEAR;step=problem+(' '+step if step else '')
        out.append(dict(key=f.stem,name=name,group=group,step=step,folder=folder,stamp=stamp,days=max(0,int((now-stamp)//86400))))
    out.sort(key=lambda x:(GROUPS.index(x['group']),-x['stamp']))
    return out,bad

def ago(days):
    return 'Today' if days==0 else 'Yesterday' if days==1 else f'{days} days ago'
