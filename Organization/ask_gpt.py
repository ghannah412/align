"""Message GPT from any Claude session on this laptop and print its answer.

    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project < message.txt
    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project --reply <id> < next.txt
    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project --keep C:/path/gpt-review.md < message.txt

GPT can read files but not change them. The first line printed is the conversation id, for --reply.
Without --reply GPT starts fresh and knows only what the message says and what it reads.
--keep is for long work: the file holds the conversation id and every message and answer, so each call carries on
the same conversation, also after a /clear. The first call makes the file.
"""
import argparse, os, re, sys, threading
from datetime import datetime
from pathlib import Path
import agents_local

def kept(path):
    """The conversation id in a --keep file, or None when there is no file yet."""
    if not path.exists():return None
    found=re.match(r'conversation ([0-9a-f-]{36})\s',path.read_text(encoding='utf-8'))
    if not found:sys.exit(f'{path} is not a --keep file: its first line should be "conversation <id>". Nothing was sent.')
    return found[1]

def keep(path,sid,msg,out):
    new=not path.exists();stamp=datetime.now().strftime('%Y-%m-%d %H:%M')
    with path.open('a',encoding='utf-8') as f:
        if new:f.write(f'conversation {sid}\n')
        f.write(f'\n## {stamp} Claude to GPT\n\n{msg}\n\n## {stamp} GPT\n\n{out}\n')

def main():
    a=argparse.ArgumentParser();a.add_argument('--folder',required=True);a.add_argument('--minutes',type=float,default=9)
    g=a.add_mutually_exclusive_group();g.add_argument('--reply');g.add_argument('--keep',type=Path)
    x=a.parse_args();sys.stdin.reconfigure(encoding='utf-8',errors='replace');sys.stdout.reconfigure(encoding='utf-8',newline='\n');msg=sys.stdin.read().strip()
    if not msg:sys.exit('No message. Pass it on standard input.')
    if not Path(x.folder).is_dir():sys.exit(f'No such folder: {x.folder}')
    if x.keep and not x.keep.parent.is_dir():sys.exit(f'No such folder: {x.keep.parent}')
    before=kept(x.keep) if x.keep else x.reply
    ending=threading.Lock();running=[]   # whoever takes the lock first, the answer or the time limit, is the one reported
    def give_up():
        # run() can be stuck on a pipe where its cancel event is never looked at, so this ends the whole program itself.
        if not ending.acquire(blocking=False):return
        try:
            print(f'GPT did not answer within {x.minutes:g} minutes.',file=sys.stderr,flush=True)
            for p in running:
                t=threading.Thread(target=agents_local.stop,args=(p,),daemon=True);t.start();t.join(10)
        finally:os._exit(1)
    timer=threading.Timer(x.minutes*60,give_up);timer.daemon=True;timer.start()
    failed=None
    try:sid,out=agents_local.run('GPT',before,False,x.folder,msg,threading.Event(),running.append)
    except Exception as e:failed=e
    if not ending.acquire(blocking=False):threading.Event().wait()   # give_up() is ending the program
    if failed:sys.exit(f'GPT failed: {failed}')
    print(f'conversation {sid}\n\n{out}')
    if x.keep:keep(x.keep,sid,msg,out)
if __name__=='__main__':main()
