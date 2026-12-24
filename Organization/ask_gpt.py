"""Message GPT from any Claude session on this laptop and print its answer.

    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project < message.txt
    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project --reply <id> < next.txt

GPT can read files but not change them. The first line printed is the conversation id, for --reply.
Without --reply GPT starts fresh and knows only what the message says and what it reads.
"""
import argparse, os, sys, threading
from pathlib import Path
import agents_local

def main():
    a=argparse.ArgumentParser();a.add_argument('--folder',required=True);a.add_argument('--reply');a.add_argument('--minutes',type=float,default=9)
    x=a.parse_args();sys.stdin.reconfigure(encoding='utf-8',errors='replace');sys.stdout.reconfigure(encoding='utf-8',newline='\n');msg=sys.stdin.read().strip()
    if not msg:sys.exit('No message. Pass it on standard input.')
    if not Path(x.folder).is_dir():sys.exit(f'No such folder: {x.folder}')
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
    try:sid,out=agents_local.run('GPT',x.reply,False,x.folder,msg,threading.Event(),running.append)
    except Exception as e:failed=e
    if not ending.acquire(blocking=False):threading.Event().wait()   # give_up() is ending the program
    if failed:sys.exit(f'GPT failed: {failed}')
    print(f'conversation {sid}\n\n{out}')
if __name__=='__main__':main()
