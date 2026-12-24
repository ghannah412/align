import json, subprocess as sp, shutil, threading, os
from pathlib import Path
from uuid import UUID

def exe(agent):
    if agent=='Claude':
        p=Path.home()/'.local/bin/claude.exe'
    else:
        p=max((Path.home()/'AppData/Local'/'OpenAI/Codex/bin').glob('*/codex.exe'),key=lambda x:x.stat().st_mtime,default=None)
    if p and p.exists(): return str(p)
    return shutil.which('claude.exe' if agent=='Claude' else 'codex.exe')

# Codex also comes with tools that work outside the fence: a browser, computer use, and the accounts connected in ChatGPT
# (Jira, GitHub and so on). Align runs it without the user's settings and with those switched off.
OFF=('apps','plugins','remote_plugin','browser_use','browser_use_external','in_app_browser','computer_use','in_app_local_automation','multi_agent','image_generation')
PLAIN=['--ignore-user-config','-c','windows.sandbox="unelevated"']+[x for f in OFF for x in ('--disable',f)]

def fence(*extra):
    """Codex settings that allow writing in the working folder and the extra folders, and nowhere else.
    Without them it also allows the Windows temp folder and the folders in the user's own settings."""
    roots=','.join("'"+str(x)+"'" for x in extra)
    return [x for s in ('sandbox_mode="workspace-write"','windows.sandbox="unelevated"',f'sandbox_workspace_write.writable_roots=[{roots}]',
        'sandbox_workspace_write.network_access=false','sandbox_workspace_write.exclude_tmpdir_env_var=true',
        'sandbox_workspace_write.exclude_slash_tmp=true') for x in ('-c',s)]

def command(agent,sid,edit):
    program=exe(agent)
    if not program: raise RuntimeError(agent+' CLI missing')
    if sid is not None: sid=str(UUID(sid))
    if agent=='Claude':
        tools='Read,Glob,Grep'+(',Edit,Write' if edit else '')
        return [program,'-p','--output-format','json','--permission-mode','acceptEdits' if edit else 'dontAsk','--tools',tools,'--strict-mcp-config']+(['--resume',sid] if sid else [])
    return [program,'exec']+PLAIN+(fence() if edit else [])+['--sandbox','workspace-write' if edit else 'read-only','--json','--skip-git-repo-check']+(['resume',sid] if sid else [])+['-']

def parse(agent,out):
    if agent=='Claude':
        d=json.loads(out)
        if d.get('is_error'): raise RuntimeError(d.get('result','Claude failed'))
        return str(UUID(d['session_id'])),d['result']
    sid=None
    answers=[]
    # Not splitlines(): it also breaks at U+2028 and U+0085, which may stand unescaped inside a JSON string.
    for line in out.split('\n'):
        if not line.strip(): continue
        d=json.loads(line)
        if d['type']=='thread.started': sid=str(UUID(d['thread_id']))
        if d['type']=='turn.failed': raise RuntimeError(str(d.get('error')))
        if d['type']=='item.completed' and d['item']['type']=='agent_message': answers.append(d['item']['text'])
    if not sid or not answers: raise RuntimeError('No complete Codex response')
    return sid,answers[-1]

def stop(p):
    if p.poll() is None:
        sp.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,creationflags=sp.CREATE_NO_WINDOW)
        if p.poll() is None: p.kill()

def run(agent,sid,edit,folder,prompt,cancel,started=None):
    with sp.Popen(command(agent,sid,edit),cwd=folder,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,encoding='utf8',errors='replace',creationflags=sp.CREATE_NO_WINDOW) as p:
        if started: started(p)
        data=prompt
        while True:
            if cancel.is_set():
                stop(p)
                raise RuntimeError('Stopped. Check any edits already made.')
            try:
                out,err=p.communicate(data,timeout=.5)
                break
            except sp.TimeoutExpired: data=None
        if p.returncode: raise RuntimeError((err or out or 'Agent exited without output')[-1600:])
        return parse(agent,out)

def archive(sid,folder):
    # Wait for a successful native acknowledgement before detaching the ID.
    with sp.Popen([exe('GPT'),'app-server'],cwd=folder,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,encoding='utf8',creationflags=sp.CREATE_NO_WINDOW) as p:
        timer=threading.Timer(25,stop,[p])
        timer.start()
        try:
            def rpc(i,method,params):
                req=dict(method=method,params=params)
                if i: req['id']=i
                p.stdin.write(json.dumps(req)+'\n')
                p.stdin.flush()
                if not i: return
                for line in p.stdout:
                    r=json.loads(line)
                    if r.get('id')==i and 'method' not in r:
                        if 'error' in r: raise RuntimeError(str(r['error']))
                        if 'result' in r: return
                raise RuntimeError('Archive unconfirmed. Check Codex.')
            rpc(1,'initialize',dict(clientInfo=dict(name='align',version='1.0')))
            rpc(None,'initialized',{})
            rpc(2,'thread/archive',dict(threadId=str(UUID(sid))))
        finally:
            timer.cancel()
            if p.poll() is None: p.terminate()


