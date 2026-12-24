"""The two screens for handed-out work: the form that starts a job, and the page where it is approved."""
import queue, threading, time, tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
import work
from work import READY, HELD, OPEN, RUNNING, Problem
import sys
A=sys.modules.get('align_org') or sys.modules['__main__']   # the window's own colours and widgets

# What each flag means to the person approving. The first group needs a second thought before approving.
SERIOUS={'check failed':'The check fails with this change.','objection':'The checking AI still objects. Read its reason below.',
         'not reviewed':'No second AI has checked this. Its review did not finish.','nothing run':'Nothing was run. This change has only been read, not tried.'}
OTHER={'failed before':'The check was already failing before this change.','moved':'The project changed while this job ran. This is the change on top of the current version.',
       'scope':'It changed files it was not allowed to, so it can\'t be approved. Send it back or throw it away.',
       'stopped':'Align closed while this was running.','unknown':'Align could not tell whether the change reached the project.','problem':'It stopped before it was finished. The reason is below.'}

SHOWN=20000   # lines of a change on the page

def split_diff(diff):
    """[(file, lines added, lines removed)] from a git diff."""
    out=[]
    for l in diff.splitlines():
        if l.startswith('diff --git '):out.append([l.split(' b/',1)[-1],0,0]);body=False
        elif l.startswith('@@'):body=True
        elif out and body and l[:1]=='+':out[-1][1]+=1
        elif out and body and l[:1]=='-':out[-1][2]+=1
    return out

def start(ui,name,folder,goal,done):
    """Start a job from one sentence. Calls done(job number, '') or done(None, why not)."""
    box=queue.Queue()
    def run():
        try:box.put(work.look(folder))
        except (Problem,OSError) as e:box.put(str(e))
    def check():
        if box.empty():return ui.r.after(60,check)
        seen=box.get()
        if isinstance(seen,str):return done(None,seen)
        same=lambda p:p['folder'] and Path(p['folder'])==Path(folder)
        ps=ui.o.rows('select * from projects');p=next((p for p in ps if same(p)),None) or next((p for p in ps if p['name'].lower()==name.lower()),None)
        if p and p['mode'] not in ('GPT','Claude'):return done(None,'This project is set to stay local, so no AI works on it.')
        if p and not same(p):return done(None,f"Align already has a project called {name} in another folder: {p['folder']}")
        if not p and not messagebox.askyesno(name,f'First time for {name}. Claude and GPT will both read this folder:\n{folder}\n\nIs it free of customer material?'):return done(None,'Not started.')
        try:done(ui.crew.create(p['id'] if p else ui.o.add(name,'Internal','Claude',folder),goal,seen=seen),'')
        except ValueError as e:done(None,str(e))
    threading.Thread(target=run,daemon=True).start();check()

class Page(tk.Frame):
    def __init__(self,ui):
        super().__init__(ui.r,bg=A.BG);self.ui=ui;self.i=None;self.drawn=None;self.drafts={}
        A.label(self,'Handed-out work',19,A.INK,True).pack(fill='x')
        self.info=A.label(self,'',10,A.MUT);self.info.pack(fill='x',pady=(1,13))
        left=A.frame(self,A.NAV,width=330);left.pack(side='left',fill='y',padx=(0,14));left.pack_propagate(False)
        self.jobs=A.listing(left);self.jobs.bind('<<ListboxSelect>>',self.pick)
        low=A.frame(self,A.CARD);low.pack(side='bottom',fill='x',pady=(12,0))
        self.low=low;self.hint=A.label(low,'',10,A.MUT)
        self.words=tk.Text(low,bg=A.BG,fg=A.INK,insertbackground=A.INK,relief='flat',font=('Segoe UI',11),height=2,wrap='word',padx=8,pady=6)
        row=self.row=A.frame(low);row.pack(fill='x',padx=12,pady=10)
        c=ui.crew
        self.approve=A.btn(row,'Yes, use it',self.on_approve,True)
        self.back=A.btn(row,'Send back',lambda:self.do(c.send_back,self.words.get('1.0','end-1c')))
        self.throw=A.btn(row,'Throw away',lambda:self.do(c.discard))
        self.undo=A.btn(row,'Undo',lambda:self.do(c.undo))
        self.stop=A.btn(row,'Stop',lambda:self.do(c.cancel))
        self.more=A.btn(row,'Show details',self.on_more);self.more.pack(side='left');self.open=False
        mid=A.frame(self,A.NAV);mid.pack(fill='both',expand=True)
        t=self.text=tk.Text(mid,bg=A.NAV,fg=A.INK,width=1,height=1,wrap='word',relief='flat',padx=16,pady=10,font=('Segoe UI',11),spacing2=3)
        bar=ttk.Scrollbar(mid,style='Home.Vertical.TScrollbar',command=t.yview);t.config(yscrollcommand=bar.set);bar.pack(side='right',fill='y');t.pack(fill='both',expand=True)
        for k,col in (('head',A.INK),('meta',A.BLUE),('warn',A.OR),('good',A.TEAL)):t.tag_config(k,foreground=col,font=('Segoe UI',11 if k!='head' else 14,'bold'),spacing1=8,spacing3=3)
        for k,col in (('added',A.TEAL),('removed',A.OR),('same',A.MUT)):t.tag_config(k,foreground=col,font=('Consolas',10),wrap='none')
    def do(self,fn,*args):
        try:fn(self.i,*args)
        except ValueError as e:return messagebox.showinfo('Handed-out work',str(e))
        self.words.delete('1.0','end');self.refresh()
    def on_more(self):
        self.open=not self.open;self.more.config(text='Hide details' if self.open else 'Show details');self.drawn=None;self.refresh()
    def on_approve(self):
        bad=[SERIOUS[f] for f in self.ui.crew.job(self.i)['flags'].split(',') if f in SERIOUS]
        if bad and not messagebox.askyesno('Use it anyway?','Before this goes into your project:\n\n'+'\n'.join('•  '+x for x in bad)+'\n\nUse it anyway?',default='no'):return
        self.do(self.ui.crew.approve)
    def pick(self,e):
        s=self.jobs.curselection()
        if s:self.refresh(self.ids[s[0]])
    def refresh(self,i=None):
        c=self.ui.crew;rows=c.rows('select w.*,p.name as project from work w join projects p on w.p=p.id order by w.id desc')
        self.ids=[r['id'] for r in rows];was=self.i;self.i=i or self.i or (self.ids[0] if rows else None)
        A.show(self.jobs,[(r['id'],f"  {'●' if r['state'] in OPEN else '▸' if r['state'] in RUNNING else ' '}  #{r['id']}  {r['project'][:14]}   {r['state']}") for r in rows],self.i)
        for n,r in enumerate(rows):self.jobs.itemconfig(n,fg=A.OR if r['state'] in OPEN else A.TEAL if r['state'] in RUNNING else A.MUT)
        if was!=self.i:   # each job keeps its own half-written words
            self.drafts[was]=self.words.get('1.0','end-1c');self.words.delete('1.0','end');self.words.insert('1.0',self.drafts.get(self.i,''))
        n=sum(r['state'] in OPEN for r in rows)
        self.info.config(text=f"{n} waiting for your answer." if n else 'Nothing is waiting for you.' if rows else 'Nothing here yet. Go to "All my projects", pick one and type what you want done.',fg=A.OR if n else A.MUT)
        j=c.job(self.i) if self.i else None;s=j['state'] if j else '';ask=j and 'question' in j['flags']
        for b in (self.approve,self.back,self.throw,self.undo,self.stop,self.hint,self.words):b.pack_forget()
        for b,on in ((self.approve,s==READY),(self.back,s in OPEN),(self.throw,s in OPEN),(self.undo,s=='Approved'),(self.stop,s in RUNNING and s not in ('Merging','Undoing'))):
            if on:b.pack(side='right',padx=(7,0))
        if s in OPEN:
            self.back.config(text='Answer' if ask else 'Send back')
            self.hint.config(text='Your answer' if ask else 'Not right? Say what should be different and press Send back.')
            self.hint.pack(fill='x',padx=12,pady=(8,2),before=self.row);self.words.pack(fill='x',padx=12,before=self.row)
        log=c.rows('select * from work_log where w=? order by id',self.i) if j else []
        now=(self.i,s,len(log),any(x[0]==self.i for x in c.waiting))
        if now==self.drawn:return
        same=self.drawn and self.drawn[0]==self.i;at=self.text.yview()[0];self.drawn=now
        t=self.text;t.config(state='normal');t.delete('1.0','end')
        if j:self.draw(j,log)
        t.config(state='disabled');t.yview_moveto(at if same else 0)
    def draw(self,j,log):
        """What was asked, where it stands, what was done, what to know. The technical part is under Show details."""
        add=lambda x,tag='':self.text.insert('end',x+'\n',tag);flags=[f for f in j['flags'].split(',') if f];s=j['state'];ai=j['worker'];other=work.opposite(ai)
        last=lambda role:next((r['msg'] for r in reversed(log) if r['role']==role),'')
        files=split_diff(j['diff'])
        add(j['project'],'head');add(j['goal'])
        now={'Preparing':'Making a copy of the project.','Planning':f'{other} is reading the project and setting up the job.','Working':f'{ai} is doing the work in the copy.',
             'Checking':'Running the project\'s own check.','Reviewing':f'{other} is checking what {ai} did.','Merging':'Putting it into your project.','Undoing':'Taking it out of your project.',
             'Approved':'It is in your project. Undo takes it out again.','Undone':'It was taken out again. Your project is as it was before.','Thrown away':'Thrown away. '+last('You').split('. ',1)[-1],
             'Cancelled':'Stopped. Your project was not touched.',READY:'It is ready. Your project has not been touched yet.'}.get(s,'')
        if any(x[0]==j['id'] for x in self.ui.crew.waiting):now='Waiting for its turn. It starts by itself.'
        if s==HELD:now=f'{other} needs to know something first.' if 'question' in flags else 'It stopped, and it needs you.'
        add(now,'warn' if s==HELD else 'good')
        if s in RUNNING and s not in ('Merging','Undoing'):add('You don\'t have to wait here. The number beside "Handed-out work" shows when it needs you.')
        if s==HELD:add(last('Question' if 'question' in flags else 'Problem'))
        for f in flags:
            if f!='question' and not (f=='problem' and s==HELD) and (s==READY and f!='failed before' or s==HELD):add('•  '+(SERIOUS.get(f) or OTHER.get(f,f)),'warn' if f in SERIOUS else '')
        if s in OPEN+('Approved',) and files:
            add(f'What {ai} did','meta');add(last(ai))
            add('Files changed','meta')
            for f,p,m in files:add(f'•  {f}')
            if s==READY and 'not reviewed' not in flags:add(f'What {other} found','meta');add(last(f'{other}, checking'))
        if not self.open:return
        add('It has worked when','meta');add(j['done'] or 'Not settled yet.');add('Files it may change','meta');add(j['files'] or 'Not settled yet.')
        add('What was run','meta');add(last('Check') or 'Nothing.')
        if files:
            head=False;lines=j['diff'].splitlines()
            for l in lines[:SHOWN]:
                if l.startswith('diff --git '):head=True;add(l.split(' b/',1)[-1],'meta');continue
                if l.startswith('@@'):head=False
                if not head or l.startswith(('new file','deleted file','Binary','old mode','new mode')):add(l,{'+':'added','-':'removed'}.get(l[:1],'same'))
            if len(lines)>SHOWN:add(f'{len(lines)-SHOWN} more lines are not shown here. Open the copy to read them.','warn')
        add('Everything that happened','meta')
        for r in log[1:]:add(f"{r['role']}   ·   {r['stamp'][11:16]}",'warn' if r['role']=='Problem' else 'good');add(r['msg'])
