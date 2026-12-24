"""Checks for work.py. Real git and the real fence, made-up projects, scripted AI answers."""
import json, os, shutil, stat, sys, time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
import agents_local, work
from organization import Office
from work import Crew, Problem, git, outside

PASS=json.dumps(dict(action='pass',text='40 / 100 is 40 percent, as asked',unchecked=''))
HOOK='2026-12-22 12:00:00,startup,id,{},Calc,yes\n'
FAIL=json.dumps(dict(action='fail',text='loading(40,100) gives 0.4, expected 40',unchecked=''))
GOOD='def loading(flow, rating):\n    return flow / rating * 100\n'
START='def loading(flow, rating):\n    return flow / rating\n'
TEST='import calc\nassert calc.loading(40,100)==40\nprint("one check ran")\n'
PY=f'"{sys.executable}" test_calc.py'

class Bench:
    """One made-up project, with the AI replaced by a script: a list of functions or replies used in order."""
    def __init__(self,d,name,script):
        self.d=Path(d)/name;self.repo=self.d/'project';self.repo.mkdir(parents=True)
        g=lambda *a:git(self.repo,*a)
        g('init','-q','-b','main');g('config','user.name','t');g('config','user.email','t@t');g('config','core.autocrlf','false')
        self.write('calc.py',START);self.write('test_calc.py',TEST);self.write('notes.txt','a\nb\nc\n');self.commit('start')
        self.o=Office(':memory:');self.p=self.o.add('Test','Internal','Claude',str(self.repo))
        self.c=Crew(self.o,self.d/'work',self.d/'trash');self.script=list(script);self.calls=[]
        self.c.ask=self.ask
    def ask(self,provider,edit,folder,prompt,cancel,limit):
        self.calls.append((provider,edit,prompt));x=self.script.pop(0)
        if callable(x):x=x(Path(folder),cancel) or 'done'
        if cancel.is_set():raise work.Cancelled()
        return x
    def write(self,f,s):(self.repo/f).write_text(s,encoding='utf-8',newline='')
    def read(self,f='calc.py'):return (self.repo/f).read_text(encoding='utf-8')
    def commit(self,m):git(self.repo,'add','-A');git(self.repo,'commit','-q','-m',m)
    def make(self,line=PY,files='calc.py'):
        self.i=self.c.create(self.p,'Make loading return percent','loading(40,100) is 40',files,line,'Claude');return self
    def wait(self,limit=90):
        end=time.monotonic()+limit
        while self.c.now or self.c.waiting or not self.c.events.empty():
            self.c.tick();time.sleep(.01);assert time.monotonic()<end,'stalled'
        return self
    @property
    def j(self):return self.c.job(self.i)
    def said(self):return '\n'.join(r['msg'] for r in self.o.rows('select msg from work_log where w=? order by id',self.i))
    def refuses(self,fn,*a):
        try:fn(*a)
        except ValueError as e:return str(e)
        raise AssertionError('accepted')
def edit(s=GOOD,f='calc.py'):
    def go(d,cancel):(d/f).write_text(s,encoding='utf-8',newline='')
    return go

def approve_and_undo(d):
    b=Bench(d,'approve',[edit(),PASS]);b.write('notes.txt','my unsaved words\n');b.make().wait()
    assert b.j['state']==work.READY and not b.j['flags'].replace('failed before',''),(b.j['flags'],b.said())
    assert b.read()==START and git(b.repo,'rev-parse','HEAD')==b.j['base'],'project touched before approval'
    assert '1 changed or new files' in b.said() and 'one check ran' in b.said() and '* 100' in b.j['diff']
    checker=b.calls[1];assert checker[0]=='GPT' and not checker[1] and 'done' not in checker[2].split('The change')[0].split('worked when')[0]
    b.c.approve(b.i);b.wait();assert b.j['state']=='Approved' and b.read()==GOOD,b.said()
    assert b.read('notes.txt')=='my unsaved words\n','unsaved work lost'
    b.c.undo(b.i);b.wait();assert b.j['state']=='Undone' and b.read()==START,b.said()
    assert b.read('notes.txt')=='my unsaved words\n' and len(git(b.repo,'log','--format=%h').split())==3
    time.sleep(.5);assert not list((b.d/'work').glob('job-*')),'finished copies left behind'
    assert len(git(b.repo,'worktree','list').splitlines())==1
    b.refuses(b.c.undo,b.i);b.refuses(b.c.approve,b.i)
def sent_back(d):
    b=Bench(d,'again',[edit('def loading(f, r):\n    return 7\n'),edit(),FAIL,edit(GOOD+'# checked\n'),PASS]).make().wait()
    assert b.j['state']==work.READY and b.j['try']==3 and b.script==[],b.said()
    assert 'The check failed' in b.calls[1][2] and 'expected 40' in b.calls[3][2]
    b.c.approve(b.i);b.wait();assert b.read().endswith('# checked\n') and len(git(b.repo,'log','--format=%h').split())==4
    b.c.undo(b.i);b.wait();assert b.read()==START,b.said()
def one_sentence(d):
    plan=lambda **k:json.dumps({**dict(done='loading(40,100) is 40',files='calc.py',check=PY,question=''),**k})
    b=Bench(d,'plan',['I read the project first.\n'+plan(),edit(),PASS]);b.i=b.c.create(b.p,'Percent please');b.wait()
    assert b.j['state']==work.READY and b.j['files']=='calc.py' and b.calls[0][:2]==('GPT',False) and 'one check ran' in b.said(),b.said()
    b.script=[plan(files='calc.py,notes.txt'),edit('percent\n','notes.txt'),PASS];b.c.send_back(b.i,'say so in the notes');b.wait()
    assert b.j['state']==work.READY and '* 100' in b.j['diff'] and '+percent' in b.j['diff'] and 'say so in the notes' in b.calls[-1][2],b.said()
    b=Bench(d,'ask',[plan(question='Percent of which rating?'),plan(),edit(),PASS]);b.i=b.c.create(b.p,'Percent');b.wait()
    assert b.j['state']==work.HELD and b.j['flags']=='question';b.c.send_back(b.i,'The normal one');b.wait();assert b.j['state']==work.READY and 'The normal one' in b.calls[1][2] and 'Check before' in ''.join(r['role'] for r in b.o.rows('select role from work_log'))
    for x in ('sure!',plan(files=' '),plan(done='')):
        b=Bench(d,f'bad{hash(x)}',[x]);b.i=b.c.create(b.p,'Percent');b.wait();assert b.j['state']==work.HELD and 'could not set the job up' in b.said()
def objection_kept(d):
    b=Bench(d,'objects',[edit(),FAIL,edit(GOOD+'#1\n'),FAIL,edit(GOOD+'#2\n'),FAIL]).make().wait()
    assert b.j['state']==work.READY and 'objection' in b.j['flags'] and len(b.calls)==6,b.said()
    b.script=[edit(GOOD+'#3\n'),PASS];b.refuses(b.c.send_back,b.i,' ');b.c.send_back(b.i,'Use 3');b.wait()
    assert b.j['try']==4 and 'objection' not in b.j['flags'] and 'Use 3' in b.calls[-2][2]
    b.c.discard(b.i);assert b.j['state']=='Thrown away' and b.read()==START
def bad_reviews(d):
    def boom(folder,cancel):raise Problem('GPT failed: no credit')
    for n,x in enumerate(('looks fine to me',boom,json.dumps(dict(action='pass',text='')),'[]')):
        b=Bench(d,f'review{n}',[edit(),x]).make(line='').wait()
        assert b.j['state']==work.READY and b.j['flags']=='nothing run,not reviewed',(x,b.j['flags'],b.said())
def out_of_bounds(d):
    b=Bench(d,'scope',[lambda f,c:(edit()(f,c),edit('x','notes.txt')(f,c))[2:]]).make().wait()
    assert b.j['state']==work.HELD and b.j['flags']=='scope' and 'notes.txt' in b.said()
    b.refuses(b.c.approve,b.i)
    b.script=[edit(),PASS];b.c.send_back(b.i,'Only calc.py');b.wait();assert b.j['state']==work.READY and 'Only calc.py' in b.calls[-2][2] and 'previous try' not in b.calls[-2][2]
    def own(f,c):edit()(f,c);git(f,'commit','-qam','mine')
    def link(f,c):(f/'.git').unlink();(f/'.git').write_text('gitdir: C:/elsewhere')
    for n,(x,word) in enumerate(((own,'its own commit'),(link,'git link'),(lambda f,c:'Which rating do you mean?','changed nothing'))):
        b=Bench(d,f'broke{n}',[x]).make(line='').wait();assert b.j['state']==work.HELD and word in b.said(),b.said();b.refuses(b.c.approve,b.i)
def moved_on(d):
    b=Bench(d,'moved',[edit(),PASS,FAIL]).make().wait();b.write('notes.txt','newer\n');b.commit('newer')
    b.c.approve(b.i);b.wait();assert b.j['state']==work.READY and b.j['flags']=='objection,moved' and len(b.calls)==3 and b.read()==START,b.said()
    assert 'notes.txt' not in b.j['diff'];b.c.approve(b.i);b.wait();assert b.j['state']=='Approved' and b.read()==GOOD and b.read('notes.txt')=='newer\n'
    b=Bench(d,'clash',[edit(),PASS]).make().wait();b.write('calc.py',START.replace('rating\n','rating * 1000\n'));b.commit('newer')
    b.c.approve(b.i);b.wait();assert b.j['state']==work.HELD and 'clashes' in b.said() and '1000' in b.read(),b.said()
def in_the_way(d):
    b=Bench(d,'unsaved',[edit(),PASS]).make().wait();b.write('calc.py','mine\n')
    b.c.approve(b.i);b.wait();assert b.j['state']==work.READY and b.read()=='mine\n' and 'unsaved or untracked work' in b.said()
    b.write('calc.py',START);git(b.repo,'checkout','-q','-b','other')
    b.c.approve(b.i);b.wait();assert b.j['state']==work.READY and 'on branch other' in b.said();git(b.repo,'checkout','-q','main')
    b.c.approve(b.i);b.wait();assert b.j['state']=='Approved'
    b.write('calc.py','mine\n');b.c.undo(b.i);b.wait();assert b.j['state']=='Approved' and b.read()=='mine\n','undo over unsaved work'
    b.commit('mine');b.c.undo(b.i);b.wait();assert b.j['state']=='Approved' and 'Newer work' in b.said() and b.read()=='mine\n'
    assert not git(b.repo,'status','--porcelain')
def stopped(d):
    def slow(f,cancel):
        end=time.monotonic()+20
        while not cancel.is_set() and time.monotonic()<end:time.sleep(.02)
    b=Bench(d,'cancel',[slow]).make(line='')
    while b.j['state']!='Working':b.c.tick();time.sleep(.01)
    first=b.i;b.make(line='');second=b.i;assert b.c.waiting and b.j['state']=='Preparing' and set(b.o.active)=={'work-GPT','work-Claude'}
    b.make(line='');b.c.cancel(b.i);assert b.j['state']=='Cancelled' and len(b.c.waiting)==1;b.script+=[edit(),PASS];b.i=first
    b.o.request(b.p,'ordinary request');b.o.tick();assert not b.o.rows("select 1 from jobs where state='Running'")
    b.o.rows('select 1');b.o.db.execute("update jobs set state='Cancelled'");b.c.cancel(b.i);b.wait();assert b.j['state']=='Cancelled' and b.c.job(second)['state']==work.READY and not b.o.active and b.read()==START,(b.j['state'],b.c.job(second)['state'],[r['msg'] for r in b.o.rows('select msg from work_log where w=?',second)])
    b=Bench(d,'slowcheck',[edit()]).make(line=f'"{sys.executable}" -c "import time;time.sleep(60)"')
    while b.j['state']!='Checking':b.c.tick();time.sleep(.01)
    time.sleep(3);t=time.monotonic();b.c.cancel(b.i);b.wait();assert b.j['state']=='Cancelled' and time.monotonic()-t<8
def not_in_the_open(d):
    """From GPT's review, 2026-12-22."""
    b=Bench(d,'inner',[]);sub=b.repo/'sub';sub.mkdir();p=b.o.add('Sub','Internal','GPT',str(sub));assert 'part of a larger git project' in b.refuses(b.c.create,p,'a','b','*','','GPT')
    b=Bench(d,'ignored',[lambda f,c:(edit()(f,c),edit('','.gitignore')(f,c),edit('theirs','local.ini')(f,c))[3:],PASS]);b.write('.gitignore','local.ini\n');b.commit('i');b.write('local.ini','mine')
    b.make(files='*').wait();b.c.approve(b.i);b.wait();assert b.read('local.ini')=='mine' and b.j['state']==work.READY and b.read()==START,b.said()
    b=Bench(d,'renamed',[edit(),PASS]).make(line='').wait();(b.repo/'calc.py').rename(b.repo/'other.py');b.commit('rename')
    b.c.approve(b.i);b.wait();assert b.j['state']==work.HELD and b.read('other.py')==START,b.said()
    def look(f,c):assert (f/'calc.py').read_text()==GOOD and not (f/'made.txt').exists();return PASS
    b=Bench(d,'rewrites',[edit(),look]);b.write('fmt.py',"open('calc.py','a').write('#x');open('made.txt','w').write('y')");b.commit('f')
    b.make(line=f'"{sys.executable}" fmt.py').wait();assert b.j['state']==work.READY and not b.j['flags'] and '#x' not in b.j['diff'],b.said()
    import align_org,work_ui
    assert work_ui.split_diff('diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n--- a\n+++ b\n')==[['x',1,1]]
def rewritten(d):
    b=Bench(d,'switched',[edit(),PASS]).make(line='').wait();real=b.c.copy;b.c.approve(b.i);b.wait()
    def switch(*a):git(b.repo,'checkout','-q','-b','other');return real(*a)
    b.c.copy=switch;b.c.undo(b.i);b.wait();assert b.j['state']=='Approved' and b.read()==GOOD and 'switched to other' in b.said(),b.said()
    git(b.repo,'checkout','-q','main');git(b.repo,'reset','-q','--hard','HEAD~1')
    with b.o.db:b.c.put(b.i,state='Undoing')
    b.c=Crew(b.o,b.d/'work',b.d/'trash');b.wait();assert b.j['state']==work.HELD and b.j['flags']=='unknown'
    b=Bench(d,'stale',[edit('def loading(f, r):\n    return 7\n'),edit(),PASS]);b.write('t.py',"import os,tempfile\np=tempfile.gettempdir()+'/ok'\nif not os.path.exists(p):\n    open(p,'w').close();import calc;assert calc.loading(40,100)==40\n");b.commit('c')
    b.make(line=f'"{sys.executable}" t.py').wait();assert b.j['try']==2 and b.j['state']==work.READY,b.said()
    b=Bench(d,'history',[edit(),PASS]).make().wait();b.c.approve(b.i);b.wait();git(b.repo,'reset','-q','--hard','HEAD~1');b.write('calc.py',GOOD);b.commit('mine')
    b.c.undo(b.i);b.wait();assert b.j['state']=='Approved' and b.read()==GOOD and 'rewritten' in b.said(),b.said()
    b=Bench(d,'gone',[edit(),PASS]).make().wait()
    with b.o.db:b.c.put(b.i,state='Merging')
    (b.repo/'.git').rename(b.d/'away');b.c=Crew(b.o,b.d/'work',b.d/'trash');b.wait();assert b.j['state']==work.HELD and b.j['flags']=='unknown',b.said()
    b.c.discard(b.i);assert 'could not tell' in b.said() and 'Nothing reached' not in b.said()
    b=Bench(d,'cache',[lambda f,c:None if (f/'c.tmp').exists() else edit()(f,c),PASS]);b.write('.gitignore','*.tmp\n');b.write('t.py',"open('c.tmp','w').write('x')");b.commit('c')
    b.make(line=f'"{sys.executable}" t.py').wait();assert b.j['state']==work.READY,b.said()
    b=Bench(d,'mv',[lambda f,c:(f/'notes.txt').rename(f/'words.txt') and None,PASS]).make(line='',files='*').wait();assert '-a' in b.j['diff'] and '+++ b/words.txt' in b.j['diff']
def take_turns(d):
    b=Bench(d,'turns',[]);b.i=1;seen=[0];real=work.git
    def shaky(folder,*a,**k):
        if a[:2]==('worktree','add') and seen[0]<2:seen[0]+=1;raise Problem('git worktree failed: commondir')
        return real(folder,*a,**k)
    work.git,keep=shaky,work.git
    try:assert b.c.copy(dict(id=1,folder=str(b.repo)),1,'HEAD').is_dir() and seen[0]==2
    finally:work.git=keep
def reopened(d):
    b=Bench(d,'crash',[edit(),PASS]).make().wait();o=b.o
    def again(state):
        with o.db:b.c.put(b.i,state=state)
        b.c=Crew(o,b.d/'work',b.d/'trash');b.c.ask=b.ask;b.wait();return b.j['state']
    assert again('Merging')==work.READY
    git(b.repo,'merge','-q','--ff-only',b.j['sha']);assert again('Merging')=='Approved' and again('Undoing')=='Approved'
    b.c.undo(b.i);b.wait();assert b.j['state']=='Undone' and again('Undoing')=='Undone',b.said()
    assert again('Working')==work.HELD
def fence(d):
    probe='''import urllib.request
def t(n,f):
    try:f();print(n,'ALLOWED')
    except Exception:print(n,'blocked')
import tempfile
t('temp',lambda:tempfile.NamedTemporaryFile().close())
t('project',lambda:open(r'%s','w').write('x'))
t('Align',lambda:open('C:/Align/Work_probe_check.txt','w').write('x'))
t('gitlink',lambda:open('.git','a').write(' '))
t('web',lambda:urllib.request.urlopen('https://example.com',timeout=8))
def made():
    with tempfile.TemporaryDirectory() as d:open(d+'/a','w').write('x')
t('tempdir',made)
print("quotes & chain")'''
    b=Bench(d,'fence',[edit(),PASS]);b.write('probe.py',probe%(b.repo/'calc.py'));b.commit('probe')
    b.make(line=f'"{sys.executable}" probe.py && echo second').wait();s=b.said()
    for x in ('temp ALLOWED','tempdir ALLOWED','project blocked','Align blocked','gitlink blocked','web blocked','quotes & chain','second'):assert x in s,(x,s)
def refused(d):
    b=Bench(d,'refused',[]);bare=b.d/'bare';bare.mkdir();o=b.o
    x=o.add('No git','Internal','GPT',str(bare));y=o.add('Private','Customer')
    for p,word in ((x,'not kept in git'),(y,'local only')):assert word in b.refuses(b.c.create,p,'a','b','*','','GPT')
    for args in (('','b','*'),('a','','*'),('a','b',' , ')):b.refuses(b.c.create,b.p,*args,'','GPT')
    assert not o.rows('select 1 from work')
    for files,allowed,bad in ((['src/a.py'],'src/',[]),(['src/a/b.py','x.py'],'src/*',['x.py']),(['A.md','b.py'],'*.md, b.py',[]),(['srcx/a'],'src/',['srcx/a']),(['a/b'],'a\\b',[]),(['q'],'*',[])):
        assert outside(files,allowed)==bad,(files,allowed)
def window(d):
    """Every button on the form and the approval page, pressed in the real window."""
    import align_org as A, work_ui
    b=Bench(d,'window',[edit(),FAIL]*3);o=b.o;seen=[];yes=[True]
    A.messagebox.askyesno=lambda *a,**k:(seen.append(a[1]),yes[0])[1];A.messagebox.showinfo=lambda *a,**k:seen.append(a[1])
    PLAN=json.dumps(dict(done='40',files='calc.py',check=PY,question=''));NONE=PLAN.replace(json.dumps(PY),'""')
    b.script=[json.dumps(dict(question='Of which rating?')),PLAN,edit(),FAIL,edit(GOOD+'#1\n'),FAIL,edit(GOOD+'#2\n'),FAIL]
    note=b.d/'notes';note.mkdir();bare=b.d/'bare';bare.mkdir()
    for n in ('Calc','Bare'):(note/f'{n}.md').write_text(f'# {n}\n**Next step:** percent\n',encoding='utf-8')
    (note/'_hook.log').write_text(HOOK.format(b.repo)+HOOK.format(bare).replace('Calc','Bare'),encoding='utf-8')
    with o.db:o.db.execute('delete from projects')
    r=A.tk.Tk();r.withdraw()
    try:
        a=A.UI(r,o,note);c=a.crew;c.root=b.d/'work';c.trash=b.d/'trash';c.ask=b.ask
        def until(f,limit=60):
            end=time.monotonic()+limit
            while not f():r.update();time.sleep(.01);assert time.monotonic()<end,'window stalled'
        idle=lambda:(until(lambda:not c.now and not c.waiting and c.events.empty()),r.update());state=lambda:c.job(1)['state'];on=lambda w:w.winfo_manager()=='pack'
        def pick(n):a.overview();until(lambda:a.tree.exists('note:'+n));a.tree.selection_set('note:'+n);r.update()
        a.handed_out();p=a.work;assert not on(p.approve) and 'Nothing here yet' in p.info['text']
        pick('Bare');a.want.insert(0,'x');a.give.invoke();until(lambda:'not kept in git' in a.wanthint['text']);a.want.delete(0,'end')
        pick('Calc');a.give.invoke();assert 'Type what you want' in a.wanthint['text']
        a.want.insert(0,'percent');yes[0]=False;a.give.invoke();until(lambda:a.wanthint['text']=='Not started.');assert 'customer' in seen[-1] and not o.rows('select 1 from work') and a.want.get()=='percent'
        tops=len([x for x in r.winfo_children() if isinstance(x,A.tk.Toplevel)]);yes[0]=True;a.give.invoke();until(lambda:p.winfo_manager())
        assert tops==0 and a.want.get()=='' and on(p.stop) and not on(p.words)
        a.quit();assert 'before closing' in seen[-1];idle();text=lambda:p.text.get('1.0','end')
        assert 'Of which rating?' in text() and p.back['text']=='Answer' and not on(p.approve) and a.handed['text'].endswith('1'),text()
        p.back.invoke();assert 'Say what' in seen[-1];p.words.insert('1.0','normal');p.back.invoke();idle()
        assert state()==work.READY and 'still objects' in text() and 'expected 40' in text() and '@@' not in text() and on(p.words),text()
        p.more.invoke();assert '@@' in text() and 'Everything that happened' in text();p.more.invoke();assert '@@' not in text()
        yes[0]=False;p.approve.invoke();assert 'still objects' in seen[-1] and state()==work.READY and b.read()==START
        yes[0]=True;b.script=[PLAN,edit(),PASS];p.words.insert('1.0','simpler');p.back.invoke();assert not on(p.approve) and on(p.stop)
        idle();n=len(seen);p.approve.invoke();idle();assert len(seen)==n and state()=='Approved' and b.read()==GOOD and on(p.undo) and not on(p.approve)
        p.undo.invoke();idle();assert state()=='Undone' and b.read()==START and not on(p.undo)
        b.script=[NONE,edit(),PASS]*2;pick('Calc');n=len(seen);a.want.insert(0,'again');a.give.invoke();until(lambda:p.winfo_manager());pick('Calc');a.want.insert(0,'and again');a.give.invoke();until(lambda:p.winfo_manager())
        assert 'Waiting for its turn' in text() and len(seen)==n;idle();assert 'Nothing was run' in text() and a.handed['text'].endswith('2')
        p.words.insert('1.0','for 3');a.handed_out(2);assert p.words.get('1.0','end-1c')=='';a.handed_out(3);assert p.words.get('1.0','end-1c')=='for 3'
        p.throw.invoke();assert c.job(3)['state']=='Thrown away' and b.read()==START and 'Nothing reached' in text()
        a.switch('All');assert a.body.winfo_manager() and not p.winfo_manager()
    finally:r.destroy()
TESTS=[approve_and_undo,one_sentence,sent_back,objection_kept,bad_reviews,out_of_bounds,moved_on,in_the_way,stopped,reopened,rewritten,not_in_the_open,fence,refused]
def tests(only=()):
    # Not tempfile: its folders are closed to everyone but the owner, and the fence then can't enter them
    d=Path(__file__).resolve().parents[1]/'Work'/'checks'/f'{time.time_ns()}';d.mkdir(parents=True)
    os.environ['GIT_CEILING_DIRECTORIES']=str(d)   # Align is a git project itself; the made-up ones must not be taken for part of it
    if not only:take_turns(d)
    with ThreadPoolExecutor(6) as pool:
        jobs=[(t.__name__,pool.submit(t,d)) for t in TESTS if not only or t.__name__ in only];bad=0
        if not only or 'window' in only:   # Tk has to stay on this thread
            jobs.append(('window',Future()))
            try:jobs[-1][1].set_result(window(d))
            except Exception as e:jobs[-1][1].set_exception(e)
        for name,f in jobs:
            e=f.exception()
            if e:
                import traceback;bad+=1;print('FAILED',name);traceback.print_exception(e)
        assert not bad,f'{bad} of {len(jobs)} failed'
    def writable(fn,path,_):os.chmod(path,stat.S_IWRITE);fn(path)
    for left in range(20,-1,-1):   # the last cleanup may still be running
        try:shutil.rmtree(d,onerror=writable);break
        except OSError:
            if not left:raise
            time.sleep(.5)
    print(f'Handed-out work passed: {len(jobs)} groups, real git and the real fence, scripted AI answers')
if __name__=='__main__':tests(sys.argv[1:])
