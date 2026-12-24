from align_org import *
from tempfile import TemporaryDirectory
def run(o,runner):
    for _ in range(500):
        o.tick(runner)
        if not o.active:return
        time.sleep(.005)
    raise AssertionError('stalled')
def ok(j,prompt):return json.dumps(dict(action='ok',text='checked'))
def tests():
    with TemporaryDirectory() as d:
        file=Path(d)/'state.db'
        o=Office(file)
        for i in range(80):
            p=o.add(str(i),'Software',('Claude','GPT')[i%2],d,'alpha')
            o.request(p,'check')
        o.tick(ok);assert len(o.active)==2
        run(o,ok)
        assert len(o.rows("select * from jobs where state='Done'"))==80
        assert o.rows("select count(*) from log where role='Dispatch'")[0][0]==320
        assert all(j['flow']=='Full' and j['attempts']==4 for j in o.rows('select * from jobs'))
        local=o.add('Private','Customer',team='alpha')
        assert not o.peers(o.project(local))
        try:o.add('Forbidden','Customer','GPT',d)
        except ValueError:pass
        else:raise AssertionError
        other=o.add('Other','Research','Claude',d,'beta')
        i=o.request(p,'test escalation')
        run(o,lambda *_:json.dumps(dict(action='delegate',target=other,text='secret')))
        assert o.job(i)['state']=='Decision' and not o.rows('select * from jobs where p=?',other)
        o.resolve(i,'continue')
        run(o,lambda j,s:json.dumps(dict(action='revise' if j['stage']=='Reviewer' else 'ok',text='fix')))
        assert o.job(i)['state']=='Decision' and o.job(i)['attempts']==5
        assert o.job(i)['stage']=='Reviewer'
        o.resolve(i,'retry')
        with o.db:o.setstate(i,'Running','Specialist')
        o.db.close();o=Office(file)
        assert o.job(i)['state']=='Decision'
        o.cancel(i);assert o.job(i)['state']=='Cancelled'
        o.db.close()
    print('80 projects, 320 simulated calls, limits, isolation, retry, escalation, recovery and cancellation passed')
def parser_test():
    sid='12345678-1234-4123-8123-123456789abc'
    answer=json.dumps(dict(action='ok',text='Finished'))
    events=[dict(type='thread.started',thread_id=sid)]
    for msg in ('I will check the files.',answer):
        events.append(dict(type='item.completed',item=dict(type='agent_message',text=msg)))
    assert agents_local.parse('GPT','\n'.join(map(json.dumps,events)))==(sid,answer)
    odd='one\u2028two\u2029three\x85four'
    events[-1]['item']['text']=odd
    assert agents_local.parse('GPT','\n'.join(json.dumps(e,ensure_ascii=False) for e in events)+'\n')==(sid,odd)
    print('Codex parser passed: final JSON after progress note, unusual line separators kept')
def ask_test():
    """Runs the real ask_gpt.py with a stand-in for codex.exe."""
    import subprocess as sp,sys
    sid='12345678-1234-4123-8123-123456789abc'
    answer=json.dumps(dict(type='thread.started',thread_id=sid))+'\n'+json.dumps(dict(type='item.completed',item=dict(type='agent_message',text='fine')))
    sleep='import time;time.sleep(25)'
    children=dict(answers=f'import sys;sys.stdin.read();print({answer!r})',
        toolate=f'import sys,time;sys.stdin.read();time.sleep(5);print({answer!r})',silent=sleep,unread=sleep,leftover=f'import subprocess,sys;subprocess.Popen([sys.executable,"-c",{sleep!r}])')
    def start(child,*extra):
        code=f"import sys;sys.path.insert(0,{str(Path(__file__).parent)!r});import agents_local,ask_gpt,time;agents_local.stop=(lambda p:time.sleep(6)) if {child=='toolate'} else agents_local.stop;agents_local.command=lambda *a:[sys.executable,'-c',{children[child]!r}];sys.argv[1:]={['--folder','.',*extra]!r};ask_gpt.main()"
        return sp.Popen([sys.executable,'-B','-c',code],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
    out,err=start('answers').communicate(b'hi',timeout=20)
    assert out==f'conversation {sid}\n\nfine\n'.encode(),(out,err)
    for child in ('silent','unread','leftover'):
        t=time.monotonic();p=start(child,'--minutes','0.05');p.stdin.write(b'x'*200000);p.stdin.close()
        # Only the exit is awaited: the leftover program still holds the pipes.
        assert p.wait(15)==1 and time.monotonic()-t<15,child
        assert b'did not answer within 0.05 minutes' in p.stderr.readline(),child
    p=start('toolate','--minutes','0.05');out,err=p.communicate(b'hi',timeout=20)
    assert p.returncode==1 and not out and b'did not answer' in err,(p.returncode,out,err)
    p=sp.run([sys.executable,'-B',str(Path(__file__).with_name('ask_gpt.py')),'--folder','.','--reply',''],input=b'hi',capture_output=True,timeout=20)
    assert p.returncode==1 and not p.stdout and b'GPT failed' in p.stderr,p
    print('Messaging passed: plain line endings, blank id refused, time limit holds when GPT is silent, not reading, late or leaves a program behind')
def reply_test():
    want=dict(action='revise',text='Fix {"a": 1} here')
    s=json.dumps(want)
    for out in (s,'```json\n'+s+'\n```','Done checking. Two things need fixing.\n\n'+s,'Note.\n```json\n'+s+'\n```','{"x":1}\n'+s,'Done.\n\t'+s):assert reply(out)==want,out
    for out in ('No JSON here',s+'\nBut ignore that.','I would return '+s,'{"x":1}'):
        try:data=reply(out)
        except ValueError:continue
        assert 'action' not in data,out
    print('Replies passed: text before the JSON accepted, text after it still held')

def quick_tests():
    from unittest.mock import patch
    with TemporaryDirectory() as d:
        file=Path(d)/'quick.db'
        o=Office(file)
        g=o.add('G','Internal','GPT',d,'same')
        c=o.add('C','Internal','Claude',d,'same')
        def exercise(i,replies,providers,state):
            calls=[]
            def fake(provider,sid,edit,folder,prompt,cancel):
                calls.append((provider,edit,prompt))
                return None,replies[len(calls)-1]
            with patch.object(agents_local,'run',fake):
                run(o,None)
            assert [a for a,_,_ in calls]==providers,calls
            assert o.job(i)['flow']=='Quick' and o.job(i)['state']==state,dict(o.job(i))
            for _,edit,prompt in calls:
                assert not edit
                rules=prompt.split('Recent completed work:')[0].lower()
                for term in ('read only','external actions','customer data','escalate when unsure'):
                    assert term in rules
                assert all(x not in rules for x in ('manager','linked team','delegate'))
                if 'reviewer' in rules:assert 'do not rewrite' in rules
            return calls
        def reply(text,action='ok',**kw):
            return json.dumps(dict(text=text,action=action,**kw))
        work,check,fix,rev=reply('original'),reply('verified'),reply('fixed'),reply('change','revise')
        pair=['GPT','Claude']
        for p,providers in ((g,pair),(c,pair[::-1])):
            i=o.request(p,'simple','Quick')
            exercise(i,[work,check],providers,'Done')
            assert o.job(i)['answer']=='original\n\nReviewer: verified'
        for last,state in ((check,'Done'),(rev,'Decision')):
            i=o.request(g,'revision','Quick')
            exercise(i,[work,rev,fix,last],pair*2,state)
            assert o.job(i)['attempts']==4
            if state=='Done':assert o.job(i)['answer']=='fixed\n\nReviewer: verified'
            else:
                assert o.job(i)['stage']=='Specialist'
                o.resolve(i,'include the missing evidence')
                calls=exercise(i,[reply('new evidence'),check],pair,'Done')
                assert 'include the missing evidence' in calls[0][2]
                assert o.job(i)['answer']=='new evidence\n\nReviewer: verified'
        for bad in (reply('blocked','escalate'),'broken JSON',None,reply('  '),reply('pass','delegate',target=c)):
            for first in ([],[work]):
                i=o.request(g,'blocked','Quick')
                exercise(i,first+[bad],pair[:len(first)+1],'Decision')
                assert not o.rows('select id from jobs where parent=?',i)
                o.resolve(i,'continue')
                exercise(i,[work,check][len(first):],pair[len(first):],'Done')
        assert not o.rows('select id from jobs where parent is not null')
        i=o.request(g,'retry at review','Quick')
        exercise(i,[work,'broken'],pair,'Decision')
        o.resolve(i,'retry review')
        exercise(i,[rev,fix,rev],['Claude','GPT','Claude'],'Decision')
        assert o.job(i)['stage']=='Specialist'
        for running in (True,False):
            i=o.request(g,'restart','Quick')
            with o.db:
                o.setstate(i,'Running','Specialist')
                o.db.execute('update jobs set attempts=1 where id=?',(i,))
            if not running:o.accept(i,work)
            o.db.close()
            o=Office(file)
            assert o.job(i)['state']=='Decision' and o.job(i)['flow']=='Quick'
            o.cancel(i)
        for mode in ('Local','Demo'):
            p=o.add(mode,'Test',mode)
            i=o.request(p,'example','Quick')
            assert o.job(i)['flow']=='Full' and o.job(i)['stage']=='Manager'
            if mode=='Demo':
                run(o,ok)
                assert o.job(i)['attempts']==4
            else:assert o.job(i)['state']=='Local'
        o.db.close()
    print('Quick passed: both provider orders, 2/4 calls, revision limit, decisions, retry, delegation blocked, restart, Local and Demo')

def migration_test():
    import importlib.util
    source=Path(__file__).resolve().parents[1]/'old-version'/'organization.py'
    spec=importlib.util.spec_from_file_location('original_organization',source)
    old=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    with TemporaryDirectory() as d:
        file=Path(d)/'history.db'
        o=old.Office(file)
        p=o.add('Original','Internal','GPT',d)
        i=o.request(p,'completed')
        run(o,ok)
        pending=o.request(p,'pending')
        def snapshot(o):
            return [[dict(row) for row in o.rows('select * from '+table+' order by id')]
                    for table in ('projects','jobs','log')]
        before=snapshot(o)
        assert 'flow' not in before[1][0]
        o.db.close()
        o=Office(file)
        after=snapshot(o)
        for row in after[1]:assert row.pop('flow')=='Full'
        assert before==after
        run(o,ok)
        assert o.job(pending)['attempts']==4 and o.job(pending)['state']=='Done'
        o.db.close()
    print('Original database passed: all project, request and log fields preserved, old requests Full')

def window_test():
    from unittest.mock import patch
    with TemporaryDirectory() as d, patch.object(UI,'tick',lambda self:None):
        r=tk.Tk()
        r.withdraw()
        o=Office(':memory:')
        try:
            p=o.add('First','Internal','GPT',d,'A')
            q=o.add('Second','Internal','Claude',d,'A')
            a=UI(r,o)
            assert a.flow.current()==0 and a.flow.winfo_manager()
            a.input.insert('1.0','small')
            a.send()
            run(o,ok)
            a.refresh()
            assert 'Quick' in a.detail['text']
            for role in ('Specialist','Reviewer'):assert role in a.feed.get('1.0','end')
            for mode in ('Demo','Local'):
                a.setproject(o.add(mode,'Test',mode))
                assert not a.flow.winfo_manager()
            a.setproject(p)
            a.flow.current(1)
            a.input.insert('1.0','large')
            a.send()
            def linked(j,prompt):
                if j['stage']=='Manager' and not j['parent']:
                    return json.dumps(dict(action='delegate',target=q,text='help'))
                return ok(j,prompt)
            run(o,linked)
            a.refresh()
            assert 'Full' in a.detail['text'] and 'Reviewer' not in a.feed.get('1.0','end')
            jobs=o.rows('select * from jobs where id=? or parent=?',a.j,a.j)
            assert len(jobs)==2 and all(j['state']=='Done' and j['attempts']==4 and j['flow']=='Full' for j in jobs)
        finally:
            r.destroy()
            o.db.close()
    print('Hidden window passed: Quick default, request details, conversation, Demo/Local controls, linked Full 8 calls')

def notes_test():
    """Wordings copied from real handoff notes, with made-up project names."""
    cases=[
        ('**Next step:** none for Claude until Greg decides on the scope.',notes.YOU),
        ("## Next step\nWaiting on Greg (how the variant is judged).",notes.YOU),
        ('# Done 1 Dec\nAll merged, NOT pushed: Greg\'s call.',notes.YOU),
        ("Next step: nothing waiting here. All pushed (22c36f9, Greg OK). No runs without Greg's OK.",notes.NONE),
        ('# UPDATE (replaces every "next step" below)\n**Exact next step:** draw the first concepts.\n- Greg stopped layout 1.',notes.GO),
        ("Next step: read GPT's answer in Tasks/1. Then fix the table.",notes.OTHER),
        ('Next step: none. Wait for SPP.',notes.OTHER),
        ('Next step: waiting for Greg to decide the scope.',notes.YOU),
        ('Next step: Greg needs to pick a layout.',notes.YOU),
        ("Next step: waiting for Greg's coordinator to merge.",notes.OTHER),
        ('Next step: waiting for Greg\u2019s coordinator to merge.',notes.OTHER),
        ("Next step: waiting for Greg's approval.",notes.YOU),
        ("Next step: Greg's go on building the export.",notes.YOU),
        ('All merged. Pushing it is Greg\u2019s call.',notes.YOU),
        ('## NEXT STEP: nothing to build. Only waits; check each.\n- never ask Greg about swings again',notes.OTHER),
        ('## Next step (12-18 16:30)\nDONE: video built.',notes.NONE),
        ('Nothing left. Added the skill.',notes.NONE),
        ('# Handoff\nRepo: C:/x, branch master.',notes.UNCLEAR)]
    for text,want in cases:assert notes.classify(text)[0]==want,(text,notes.classify(text))
    from pathlib import Path
    with TemporaryDirectory() as d:
        d=Path(d);r=tk.Tk();r.withdraw();o=Office(':memory:')
        try:
            (d/'First_Tool.md').write_text(cases[0][0],encoding='utf-8')
            (d/'calm-hopper-0a1b2c.md').write_text(cases[9][0],encoding='utf-8')
            (d/'_skip.md').write_text('x',encoding='utf-8')
            (d/'_hook.log').write_text('2026-12-22 10:00:00,startup,id,C:/A/Big_Tool/.claude/worktrees/calm-hopper-0a1b2c,calm-hopper-0a1b2c,yes\n',encoding='utf-8')
            before={f.name:f.read_bytes() for f in d.iterdir()}
            a=UI(r,o,d)
            def loaded():
                end=time.monotonic()+10
                while a.reading:
                    r.update();time.sleep(.01);assert time.monotonic()<end,'list never loaded'
            a.overview();loaded();t=a.tree
            assert [t.item(k,'text') for g in t.get_children() for k in t.get_children(g)]==['First Tool','Big Tool / calm-hopper']
            t.selection_set('note:First_Tool');a.home_pick();assert 'until Greg decides' in a.homestep.get('1.0','end') and a.openfolder['state']=='disabled'
            (d/'First_Tool.md').write_text(cases[4][0],encoding='utf-8');a.load_home();loaded()
            assert t.parent('note:First_Tool')==notes.GO and t.selection()==('note:First_Tool',)
            (d/'First_Tool.md').write_text(cases[0][0],encoding='utf-8')
            assert before=={f.name:f.read_bytes() for f in d.iterdir()}
            (d/'Moved.md').write_text('Read C:/Missing/HANDOFF.md first.',encoding='utf-8')
            (d/'Nul.md').write_text('Read C:/bad\0/HANDOFF.md first.',encoding='utf-8')
            (d/'Wide.md').write_text('Next step: waiting on Greg.',encoding='utf-16')
            (d/'Damaged.md').write_bytes(b'Next step: \xff\xfe')
            a.load_home();loaded()
            assert t.parent('note:Wide')==notes.YOU
            for k,words in dict(Moved='C:/Missing/HANDOFF.md',Nul='could not be read',Damaged='text is damaged').items():
                assert t.parent('note:'+k)==notes.UNCLEAR and words in a.found[k]['step'],a.found[k]
            assert '3 could not be read' in a.homeinfo['text']
            go=threading.Event();real=notes.read
            notes.read=lambda f:(go.wait(5),real(f))[1]
            try:
                t0=time.monotonic();a.load_home();r.update();assert time.monotonic()-t0<1 and a.reading
                go.set();loaded()
            finally:notes.read=real
            a.switch('Decisions');assert a.body.winfo_manager() and not a.home.winfo_manager()
            a.notes=d/'missing';a.overview();loaded();assert 'No notes read' in a.homeinfo['text']
        finally:
            r.destroy();o.db.close()
    print('All projects passed: note wordings, side jobs, reload, nothing written, missing folder reported')

def visual():
    from PIL import ImageGrab
    r=tk.Tk();r.geometry('+35+35')
    o=Office(':memory:');a=UI(r,o)
    def shot(name):
        for _ in range(12):r.update();time.sleep(.04)
        x,y=r.winfo_rootx(),r.winfo_rooty()
        ImageGrab.grab((x,y,x+r.winfo_width(),y+r.winfo_height())).save(name+'.png')
    shot('home')
    a.send()
    t=time.monotonic()
    while o.job(a.j)['state']!='Done':
        r.update();time.sleep(.04)
        assert time.monotonic()-t<20
    assert len(o.rows("select * from jobs where state='Done'"))==2
    shot('result')
    r.geometry('1190x700')
    i=o.request(a.p,'Check integration scope')
    with o.db:o.hold(o.job(i),'The requested change crosses the approved scope. Which component should the team review first?')
    a.switch('Decisions');shot('decision');a.quit()
if __name__=='__main__':
    tests()
    parser_test()
    ask_test()
    reply_test()
    quick_tests()
    migration_test()
    window_test()
    notes_test()
    if 'visual' in __import__('sys').argv:visual()

