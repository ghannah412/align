import tkinter as tk
from tkinter import messagebox,filedialog,ttk
from organization import *
import ctypes,os,notes,work
BG='#101318';NAV='#171b22';CARD='#202630';MUT='#afbed0';INK='#f3f6fa';OR='#ff8846';TEAL='#6adebf';BLUE='#9cc8ff'
def frame(p,c=None,**kw):return tk.Frame(p,bg=c or p['bg'],**kw)
def label(p,s='',size=10,c=INK,b=False):
    return tk.Label(p,text=s,font=('Segoe UI',size,'bold' if b else 'normal'),bg=p['bg'],fg=c,anchor='w')
def btn(p,s,fn,on=False):
    return tk.Button(p,text=s,command=fn,relief='flat',bd=0,bg=OR if on else CARD,fg=BG if on else INK,activebackground='#ffc398',activeforeground=BG,cursor='hand2',font=('Segoe UI',10,'bold'),padx=11,pady=7)
def entry(p):
    return tk.Entry(p,bg=BG,fg=INK,insertbackground=INK,relief='flat',font=('Segoe UI',11))
def listing(p,h=1):
    b=tk.Listbox(p,exportselection=False,width=1,height=h,bg=p['bg'],fg=INK,selectbackground='#384453',selectforeground=INK,highlightthickness=0,bd=0,activestyle='none',font=('Segoe UI',11))
    b.pack(fill='both',expand=True)
    return b
def show(b,items,idx):
    b.delete(0,'end')
    for i,(v,s) in enumerate(items):
        b.insert('end',s)
        if v==idx:b.selection_set(i);b.see(i)

class UI:
    def __init__(self,r,o,folder=notes.NOTES):
        self.notes=folder
        self.crew=work.Crew(o);self.work=None
        self.o=o;self.r=r;self.p=self.j=None;self.filter='All';self.drafts={}
        r.geometry('1330x800');r.minsize(1190,700);r.title('Align   /   Organization');r.configure(bg=BG)
        if not o.rows('select 1 from projects'):
            o.add('Visualizer','Demo','Demo',team='Example')
            o.add('Simulation engine','Demo','Demo',team='Example')
        side=frame(r,NAV,width=230);side.pack(side='left',fill='y');side.pack_propagate(False)
        label(side,'◩  ALIGN',20,OR,True).pack(anchor='w',padx=17,pady=(16,0))
        label(side,'ORGANIZATION',9,MUT,True).pack(anchor='w',padx=19,pady=(0,20))
        btn(side,'＋  New project',self.new,True).pack(fill='x',padx=14)
        self.all=btn(side,'All my projects',self.overview);self.all.pack(fill='x',padx=14,pady=(6,0))
        self.handed=btn(side,'Handed-out work',self.handed_out);self.handed.pack(fill='x',padx=14,pady=(6,0))
        for f in ['All','Decisions','In progress']:
            w=btn(side,'All requests' if f=='All' else f,lambda f=f:self.switch(f));w.pack(fill='x',padx=14,pady=(6,0))
            if f=='Decisions':self.dec=w
        label(side,'PROJECTS',9,MUT,True).pack(anchor='w',padx=16,pady=(24,7))
        self.search=entry(side);self.search.pack(fill='x',ipady=5,padx=14);self.search.bind('<KeyRelease>',lambda e:self.refresh())
        label(side,'Filter by team or name',9,MUT).pack(anchor='w',padx=14,pady=4)
        row=frame(side);row.pack(fill='both',expand=True,padx=10,pady=8)
        self.projects=listing(row);self.projects.bind('<<ListboxSelect>>',self.choose)
        label(side,'●   Local history   /   SQLite',10,TEAL).pack(anchor='w',padx=13,pady=16)
        body=frame(r);body.pack(fill='both',expand=True,padx=18,pady=14)
        self.body=body;self.home=None
        row=frame(body);row.pack(fill='x')
        self.pause=btn(row,'Pause queue',self.toggle);self.pause.pack(side='right')
        self.priority=btn(row,'Prioritize',lambda:self.toggle('priority'));self.priority.pack(side='right',padx=7)
        self.title=label(row,'',19,INK,True);self.title.pack(fill='x')
        self.desc=label(body,'',10,MUT);self.desc.pack(fill='x',pady=(1,13))
        row=frame(body);row.pack(fill='x',pady=(0,15))
        self.metrics=[]
        for k,c in [('PROJECTS',INK),('RUNNING',TEAL),('QUEUED',BLUE),('WAITING',MUT),('DECISIONS',OR)]:
            w=frame(row,CARD,width=100,height=60);w.pack(side='left',fill='x',expand=True,padx=(0,5));w.pack_propagate(False)
            v=label(w,'0',16,c,True);v.pack(side='left',padx=10);self.metrics.append(v)
            label(w,k,9,MUT,True).pack(side='left')
        right=frame(body,NAV,width=300);right.pack(side='right',fill='y',padx=(14,0));right.pack_propagate(False)
        self.rail=label(right,'',10,OR,True);self.rail.pack(fill='x',padx=12,pady=12)
        rw=frame(right);rw.pack(fill='both',expand=True,padx=9)
        self.jobs=listing(rw);self.jobs.bind('<<ListboxSelect>>',self.pick)
        self.detail=label(right,'',10,MUT);self.detail.config(wraplength=268,justify='left');self.detail.pack(fill='x',padx=12,pady=10)
        row=frame(right);row.pack(fill='x',padx=10,pady=(0,12))
        btn(row,'Activity',self.activity).pack(side='left')
        btn(row,'Cancel request',self.cancel).pack(side='right')
        tk.Frame(right,height=1,bg='#394451').pack(fill='x')
        label(right,'TEAM & ACCESS',9,MUT,True).pack(fill='x',padx=12,pady=(13,6))
        self.team=label(right,'',10,INK);self.team.config(wraplength=272,justify='left');self.team.pack(fill='x',padx=12,pady=(0,16))
        center=frame(body,NAV);center.pack(fill='both',expand=True)
        self.header=label(center,'',11,INK,True);self.header.pack(fill='x',padx=15,pady=11)
        bottom=frame(center,CARD);bottom.pack(side='bottom',fill='x',padx=12,pady=12)
        self.hint=label(bottom,'',10,MUT);self.hint.pack(fill='x',padx=10,pady=6)
        self.input=tk.Text(bottom,bg=CARD,fg=INK,font=('Segoe UI',12),height=3,wrap='word',relief='flat',insertbackground=INK,padx=10)
        self.input.pack(fill='x');self.input.bind('<Control-Return>',lambda e:self.send(bool(self.j and self.o.job(self.j)['state']=='Decision')))
        row=frame(bottom);row.pack(fill='x',padx=9,pady=8)
        self.submit=btn(row,'Send to manager',self.send,True);self.submit.pack(side='right')
        self.reply=btn(row,'Resolve',lambda:self.send(True));self.reply.pack(side='right',padx=6)
        self.shortcut=label(row,'Ctrl + Enter',9,MUT)
        self.flow=ttk.Combobox(row,state='readonly',width=19,
                               values=('Quick (2 calls)','Full (4 to 8 calls)'))
        self.flow.current(0)
        self.flow.bind('<<ComboboxSelected>>',lambda e:self.send_label())
        self.feed=tk.Text(center,bg=NAV,fg=INK,width=1,height=1,wrap='word',relief='flat',padx=16,font=('Segoe UI',11),spacing2=3)
        self.feed.pack(fill='both',expand=True)
        for tag,c in [('user',MUT),('manager',TEAL),('warn',OR),('meta',BLUE)]:
            self.feed.tag_config(tag,foreground=c,font=('Segoe UI',10,'bold'),spacing1=8,spacing3=4)
        self.setproject(o.rows('select id from projects order by id')[0][0])
        r.protocol('WM_DELETE_WINDOW',self.quit);self.tick()
    def switch(self,f):
        self.leave();self.filter=f;self.refresh()
        if self.ids and f!='All':self.open(self.ids[0])
    def choose(self,e):
        sel=self.projects.curselection()
        if sel and self.ps[sel[0]]:
            self.filter='All';self.setproject(self.ps[sel[0]])
    def leave(self):
        self.page(self.body)
    def page(self,f):
        for x in (self.body,self.home,self.work):
            if x and x is not f:x.pack_forget()
        if not f.winfo_manager():f.pack(fill='both',expand=True,padx=18,pady=14)
    def handed_out(self,i=None):
        """Jobs an AI does in a separate copy, and the screen where they are approved."""
        if not self.home:self.build_home()   # holds the dark scrollbar style
        self.work=self.work or work_ui.Page(self)
        self.page(self.work);self.work.refresh(i)
    def hand_out(self):
        """One sentence from Greg starts a job. The AIs settle the rest."""
        sel=self.tree.selection();x=self.found.get(sel[0][5:]) if sel else None;goal=self.want.get().strip()
        if not x or not x['folder'] or self.give['state']=='disabled':return
        if not goal:return self.wanthint.config(text='Type what you want done first, in your own words.',fg=OR)
        self.give.config(state='disabled');self.wanthint.config(text='Starting...',fg=MUT)
        def done(i,why):
            self.give.config(state='normal')
            if why:return self.wanthint.config(text=why,fg=OR)
            self.want.delete(0,'end');self.home_pick();self.handed_out(i)
        work_ui.start(self,x['name'],x['folder'],goal,done)
    def overview(self):
        """Every project with a handoff note. Read from the notes on this PC, nothing is sent to an AI."""
        if not self.home:self.build_home()
        self.page(self.home)
        self.load_home()
    def build_home(self):
        h=self.home=frame(self.r);self.found={};self.reading=False;self.read_at=time.monotonic()
        row=frame(h);row.pack(fill='x')
        btn(row,'Refresh',self.load_home).pack(side='right')
        label(row,'All my projects',19,INK,True).pack(fill='x')
        self.homeinfo=label(h,'',10,MUT);self.homeinfo.pack(fill='x',pady=(1,13))
        s=ttk.Style(self.r);s.theme_use('clam')
        s.configure('Home.Treeview',background=NAV,fieldbackground=NAV,foreground=INK,borderwidth=0,rowheight=32,font=('Segoe UI',11))
        s.configure('Home.Treeview.Heading',background=CARD,foreground=MUT,borderwidth=0,relief='flat',font=('Segoe UI',10,'bold'))
        s.layout('Home.Treeview',[('Treeview.treearea',{'sticky':'nswe'})])
        s.configure('Home.Vertical.TScrollbar',background='#384453',troughcolor=NAV,bordercolor=NAV,lightcolor='#384453',darkcolor='#384453',arrowcolor=INK)
        s.map('Home.Vertical.TScrollbar',background=[('active',MUT)])
        s.map('Home.Treeview',background=[('selected','#384453')],foreground=[('selected',INK)])
        s.map('Home.Treeview.Heading',background=[('active',CARD)])
        low=frame(h,CARD);low.pack(side='bottom',fill='x',pady=(12,0))
        row=frame(low);row.pack(fill='x',padx=14,pady=(10,0))
        self.openfolder=btn(row,'Open folder',self.home_folder);self.openfolder.pack(side='right')
        self.homename=label(row,'',13,INK,True);self.homename.pack(fill='x')
        self.homestep=tk.Text(low,bg=CARD,fg=INK,height=5,wrap='word',relief='flat',font=('Segoe UI',11),padx=14,pady=8,spacing2=3,highlightthickness=0)
        self.homestep.pack(fill='x')
        row=frame(low);row.pack(fill='x',padx=14,pady=(4,12))
        self.give=btn(row,'Start',self.hand_out,True);self.give.pack(side='right',padx=(8,0))
        self.want=entry(row);self.want.pack(side='left',fill='x',expand=True,ipady=8);self.want.bind('<Return>',lambda e:self.hand_out())
        self.wanthint=label(low,'',10,MUT);self.wanthint.pack(fill='x',padx=14,pady=(0,10),before=row)
        mid=frame(h);mid.pack(fill='both',expand=True)
        t=self.tree=ttk.Treeview(mid,style='Home.Treeview',columns=('when','step'),selectmode='browse')
        for c,w,name in (('#0',330,'Project'),('when',120,'Last worked'),('step',520,'Next step')):
            t.heading(c,text=name,anchor='w');t.column(c,width=w,minwidth=90,stretch=c=='step')
        bar=ttk.Scrollbar(mid,style='Home.Vertical.TScrollbar',command=t.yview);t.config(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');t.pack(fill='both',expand=True)
        for g,c in zip(notes.GROUPS,(OR,TEAL,BLUE,MUT,MUT)):t.tag_configure(g,foreground=c,font=('Segoe UI',11,'bold'))
        t.bind('<<TreeviewSelect>>',lambda e:self.home_pick())
    def load_home(self):
        """Read in the background, so a slow or missing drive can't freeze the window or hold up requests."""
        if self.reading:return
        self.reading=True;box=queue.Queue();start=time.monotonic()
        if not self.found:self.homeinfo.config(text='Reading the notes...',fg=MUT)
        def work():
            try:box.put(notes.read(self.notes))
            except Exception as e:box.put(([],[f'{type(e).__name__}: {e}']))
        def check():
            if box.empty():
                if time.monotonic()-start>5:self.homeinfo.config(text='Still reading the notes. A folder is slow to answer.',fg=OR)
                return self.r.after(60,check)
            self.reading=False;self.read_at=time.monotonic();self.show_home(*box.get())
        threading.Thread(target=work,daemon=True).start();check()
    def show_home(self,ps,bad):
        top=self.tree.yview()[0]
        t=self.tree;keep=t.selection();shut={g:not t.item(g,'open') for g in t.get_children()}
        self.found={x['key']:x for x in ps}
        t.delete(*t.get_children())
        for g in notes.GROUPS:
            rows=[x for x in ps if x['group']==g]
            if not rows:continue
            t.insert('','end',g,text=f'{g}   {len(rows)}',tags=(g,),open=not shut.get(g,g==notes.NONE))
            for x in rows:t.insert(g,'end','note:'+x['key'],text=x['name'],values=(notes.ago(x['days']),x['step']))
        info=f'{len(ps)} notes read at {time.strftime("%H:%M")}. Sorted by the wording of each note, so open one if its group looks wrong.'
        if not ps:info='No notes read. '+' '.join(bad)
        self.homeinfo.config(text=info+(f'   {len(bad)} could not be read, see "{notes.UNCLEAR}".' if ps and bad else ''),fg=OR if bad else MUT)
        keep=[k for k in keep if t.exists(k)]
        if keep:t.selection_set(keep)
        t.yview_moveto(top)
        self.home_pick()
    def home_pick(self):
        sel=self.tree.selection();x=self.found.get(sel[0][5:]) if sel and sel[0].startswith('note:') else None
        self.homename.config(text=x['name'] if x else 'Pick a project to read its next step')
        self.homestep.config(state='normal');self.homestep.delete('1.0','end')
        if x:self.homestep.insert('1.0',f"{x['group']}    ·    {notes.ago(x['days'])}    ·    {x['folder'] or 'Folder not known'}\n\n{x['step']}")
        self.homestep.config(state='disabled')
        for w in (self.openfolder,self.give):w.config(state='normal' if x and x['folder'] else 'disabled')
        self.wanthint.config(text='What do you want done here?  Claude does it in a copy, GPT checks it, and you say yes or no.' if x and x['folder'] else '',fg=MUT)
    def home_folder(self):
        x=self.found[self.tree.selection()[0][5:]]
        box=queue.Queue()
        def work():
            try:os.startfile(os.path.normpath(x['folder']));box.put('')
            except OSError as e:box.put(f"{x['folder']}\n{e.strerror}")
        def check():
            if box.empty():return self.r.after(100,check)
            msg=box.get()
            if msg:messagebox.showinfo('Open folder',msg)
        threading.Thread(target=work,daemon=True).start();check()
    def setproject(self,p,j=None):
        self.leave()
        if self.p!=p:
            self.flow.current(0)
            self.drafts[self.p]=self.input.get('1.0','end-1c')
            self.input.delete('1.0','end');self.input.insert('1.0',self.drafts.get(p,''))
        self.p=p
        recent=self.o.rows('select id from jobs where p=? order by id desc limit 1',p)
        self.j=j or (recent[0][0] if recent else None)
        self.refresh()
    def open(self,i):self.setproject(self.o.job(i)['p'],i)
    def pick(self,e):
        sel=self.jobs.curselection()
        if sel:self.open(self.ids[sel[0]])
    def send_label(self):
        self.submit.config(text='Send Quick' if self.flow.current()==0 else 'Send to manager')
    def refresh(self):
        o=self.o;x=o.project(self.p);mode=x['mode']
        ps=o.rows('select * from projects order by portfolio,name')
        counts={r[0]:r[1] for r in o.rows('select state,count(*) from jobs group by state')}
        for w,v in zip(self.metrics,[len(ps)]+[counts.get(k,0) for k in ('Running','Queued','Waiting','Decision')]):w.config(text=v)
        self.dec.config(text=f"Decisions    {counts.get('Decision',0)}")
        n=len(o.rows('select 1 from work where state in (?,?)',*work.OPEN))
        self.handed.config(text='Handed-out work'+(f'    {n}' if n else ''),fg=OR if n else INK)
        items=[];group=None
        for p in ps:
            if self.search.get().lower() not in (p['portfolio']+' '+p['name']+' '+p['team']).lower():continue
            if p['portfolio']!=group:
                group=p['portfolio'];items.append((None,group.upper()))
            items.append((p['id'],('  Ⅱ  ' if p['paused'] else '   •  ')+p['name']))
        self.ps=[v for v,s in items];show(self.projects,items,self.p)
        for i,v in enumerate(self.ps):
            if not v:self.projects.itemconfig(i,fg=MUT)
        self.title.config(text=x['name'])
        self.pause.config(text='Resume queue' if x['paused'] else 'Pause queue')
        self.priority.config(text='★  Priority' if x['priority'] else 'Prioritize',fg=OR if x['priority'] else INK)
        self.desc.config(text=x['portfolio']+'    /    '+{'Demo':'Interactive example   •   Scripted responses only','Local':'Local only   •   Manual work log   •   No AI dispatch'}.get(mode,mode+' manager   •   Read-only project review'))
        self.team.config(text=('Local records only\nNo sharing or AI calls' if mode=='Local' else ('Scripted manager and reviewer' if mode=='Demo' else f"Manager + specialist    {mode}\nIndependent review    {opposite(mode)}")+'\nLinked teams    '+(', '.join(o.peers(x).values()) or 'None')[:90])+'\n\nLocal capacity    1 GPT  /  1 Claude')
        clause={'All':('p=?',[self.p]),'Decisions':("state='Decision'",[]),'In progress':("state in ('Running','Queued','Waiting')",[])}[self.filter]
        rows=o.rows('select * from jobs where '+clause[0]+' order by id desc',*clause[1])
        self.ids=[j['id'] for j in rows]
        self.rail.config(text={'All':'PROJECT REQUESTS','Decisions':'DECISIONS  /  ALL TEAMS','In progress':'IN PROGRESS  /  ALL TEAMS'}[self.filter]+f'    {len(rows)}')
        show(self.jobs,[(j['id'],f"#{j['id']}  {j['state']}   {j['goal'][:18]}") for j in rows],self.j)
        j=o.job(self.j) if self.j else None
        self.detail.config(text=(f"#{self.j}   {j['flow']}   /   {j['state']}   /   {j['stage']}\n"+j['goal'][:125]) if j else 'No requests yet')
        resolve=j and j['state'] in ('Decision','Local')
        self.reply.config(text='Complete' if mode=='Local' else 'Reply & retry',state='normal' if resolve else 'disabled')
        if mode in ('Claude','GPT'):
            self.shortcut.pack_forget()
            self.flow.pack(side='right',before=self.reply,padx=4)
            self.send_label()
        else:
            self.flow.pack_forget()
            self.shortcut.pack(side='left')
            self.submit.config(text='Log request' if mode=='Local' else 'Run demo')
        self.hint.config(text={'Local':'Record a task or enter the completion note.','Demo':'Try the linked-team example with an empty message.'}.get(mode,'Describe the outcome you want. Both providers may read this project.'))
        if j and j['state']=='Decision':
            self.hint.config(text='Enter guidance and press Ctrl + Enter to retry this request.')
        self.header.config(text='Project log' if mode=='Local' else 'Quick conversation' if j and j['flow']=='Quick' else 'Manager conversation' if j or mode=='Demo' else 'Project conversation')
        self.feed.config(state='normal');self.feed.delete('1.0','end')
        def add(title,body,tag):
            self.feed.insert('end',title+'\n',tag);self.feed.insert('end',body+'\n\n')
        if not j:
            add('START HERE',{'Demo':'Run the demo to see a manager ask another team for help, wait for review and bring the answer back.','Local':'Track requests and outcomes here. Local projects cannot delegate to AI or other teams.'}.get(mode,'Quick sends your goal directly to a specialist for an independent check. Full starts with a manager and can involve a linked team.'),'manager')
            if mode=='Demo':add('EXAMPLE REQUEST','Which results can we replay in the viewer without running the solver again?','meta')
        else:
            for l in o.rows("select * from log where j=? and role!='Dispatch' and (? or role not in ('Reviewer','Specialist')) order by id",self.j,j['flow']=='Quick'):
                add(l['role']+'    ·    '+l['stamp'][11:16],l['msg'],'warn' if l['role']=='Decision needed' else 'user' if l['role']=='You' else 'manager')
            if j['state'] in ('Running','Queued','Waiting'):add(j['state'].upper(),('Waiting for the partner team.' if j['state']=='Waiting' else j['stage']+'  /  '+o.provider(x,j)),'meta')
        self.feed.config(state='disabled');self.feed.see('end');self.rev=o.db.total_changes
    def send(self,resolve=False):
        text=self.input.get('1.0','end-1c').strip()
        try:
            if resolve:self.o.resolve(self.j,text)
            else:
                if self.o.project(self.p)['mode']=='Demo' and not text:text='Which results can we safely replay without another solve?'
                quick=self.o.project(self.p)['mode'] in ('GPT','Claude') and self.flow.current()==0
                self.j=self.o.request(self.p,text,'Quick' if quick else 'Full')
            self.input.delete('1.0','end');self.filter='All';self.refresh()
        except ValueError as e:messagebox.showinfo('Request',str(e))
        return 'break'
    def toggle(self,field='paused'):
        with self.o.db:self.o.db.execute(f'update projects set {field}=1-{field} where id=?',(self.p,))
        self.refresh()
    def cancel(self):
        if self.j and messagebox.askyesno('Cancel',f'Cancel request #{self.j} and its outstanding dependency?'):
            self.o.cancel(self.j);self.refresh()
    def activity(self):
        w=tk.Toplevel(self.r,bg=NAV);w.title('Team activity · snapshot')
        t=tk.Text(w,bg=NAV,fg=INK,font=('Segoe UI',11),width=86,height=28,wrap='word',padx=18,pady=14)
        t.pack(fill='both',expand=True)
        for l in self.o.rows('select l.*,p.name from log l join jobs j on l.j=j.id join projects p on j.p=p.id order by l.id desc limit 250'):
            t.insert('end',f"{l['stamp']}    {l['name']}    #{l['j']}    {l['role']}\n{l['msg']}\n\n")
        t.config(state='disabled')
    def new(self):
        w=tk.Toplevel(self.r,bg=NAV);w.title('New project');w.transient(self.r);w.grab_set()
        fields={}
        for k,opts in [('Project name',None),('Portfolio',['Software','Platform','Research','Customer']),('Manager',['Local','GPT','Claude']),('Sharing group  ·  optional',None),('Internal project folder',None)]:
            label(w,k,10,MUT,True).pack(fill='x',padx=20,pady=(12,3))
            if opts:
                t=ttk.Combobox(w,state='readonly',values=opts,font=('Segoe UI',11));t.current(0)
            else:t=entry(w)
            t.pack(fill='x',padx=20,ipady=4);fields[k]=t
        name,portfolio,mode,group,folder=fields.values()
        def browse():
            path=filedialog.askdirectory(parent=w)
            if path:folder.delete(0,'end');folder.insert(0,path)
        btn(w,'Browse…',browse).pack(anchor='w',padx=20,pady=6)
        l=label(w,'Customer projects stay local. Live projects use BOTH providers. A matching group allows automatic exchange of briefs and replies. Leave it blank to isolate a project.',10,MUT)
        l.config(justify='left',wraplength=405);l.pack(padx=20,pady=8)
        def create():
            try:
                if mode.get()!='Local' and portfolio.get()!='Customer':
                    if not messagebox.askyesno('Enable live requests',f'Allow GPT and Claude to review this internal folder and receive requests?\n{folder.get()}\nSharing group: {group.get() or "None"}\nUse only approved non-customer material. Quick normally uses 2 calls, up to 4 with a revision. Full can use up to 6 calls per team before escalation.',parent=w):return
                i=self.o.add(name.get(),portfolio.get(),mode.get(),folder.get(),group.get())
            except (ValueError,sqlite3.Error) as e:return messagebox.showerror('Project',str(e),parent=w)
            w.destroy();self.filter='All';self.search.delete(0,'end');self.setproject(i)
        btn(w,'Create project',create,True).pack(fill='x',padx=20,pady=15)
    def tick(self):
        self.o.tick()
        if self.crew.tick() and self.work and self.work.winfo_manager():self.work.refresh()
        if self.rev!=self.o.db.total_changes:self.refresh()
        if self.home and self.home.winfo_manager() and time.monotonic()-self.read_at>60:self.load_home()
        self.r.after(450,self.tick)
    def quit(self):
        if self.o.active:return messagebox.showinfo('Running requests','Cancel running requests or let them finish before closing.')
        self.o.db.close();self.r.destroy()
import work_ui
if __name__=='__main__':
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    mutex=kernel.CreateMutexW(None,False,'Local\\AlignOrganization1')
    if not mutex or ctypes.get_last_error()==183:messagebox.showinfo('Align','Cannot open another dispatcher.')
    else:
        home=Path.home()/'.align-console';home.mkdir(exist_ok=True)
        r=tk.Tk();app=UI(r,Office(home/'organization.db'));app.overview();r.mainloop()

