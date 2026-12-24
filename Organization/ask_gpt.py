"""Message GPT from any Claude session on this laptop and print its answer.

    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project < message.txt
    py -3.13 C:/Align/Organization/ask_gpt.py --folder C:/path/of/project --reply <id> < next.txt

GPT can read files but not change them. The first line printed is the conversation id, for --reply.
Without --reply GPT starts fresh and knows only what the message says and what it reads.
"""
import argparse, sys, threading
from pathlib import Path
import agents_local

def main():
    a=argparse.ArgumentParser();a.add_argument('--folder',required=True);a.add_argument('--reply');a.add_argument('--minutes',type=float,default=9)
    x=a.parse_args();sys.stdin.reconfigure(encoding='utf-8',errors='replace');sys.stdout.reconfigure(encoding='utf-8');msg=sys.stdin.read().strip()
    if not msg:sys.exit('No message. Pass it on standard input.')
    if not Path(x.folder).is_dir():sys.exit(f'No such folder: {x.folder}')
    late=threading.Event();timer=threading.Timer(x.minutes*60,late.set);timer.daemon=True;timer.start()
    try:sid,out=agents_local.run('GPT',x.reply,False,x.folder,msg,late)
    except Exception as e:sys.exit(f'GPT did not answer within {x.minutes:g} minutes.' if late.is_set() else f'GPT failed: {e}')
    print(f'conversation {sid}\n\n{out}')
if __name__=='__main__':main()
