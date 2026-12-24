from organization import *
import tempfile
with tempfile.TemporaryDirectory() as d:
    o=Office(':memory:')
    p=o.add('Prototype viewer','Software','GPT',d,'trial')
    q=o.add('Prototype engine','Software','Claude',d,'trial')
    o.request(p,'Synthetic exercise. All facts are here. Null means a missing observation. Every number, including zero, is a real measurement. Rows: t1=1.02, t2=null, t3=0, t4=0.98. First delegate to the linked engine team to classify each row as missing or measured. Include the rule and rows in the delegation. Then use their answer to draft a one-sentence display rule. Do not access files. Limit each reply to 50 words.')
    t=time.monotonic()
    while time.monotonic()-t<180:
        o.tick()
        if not o.active:break
        time.sleep(.3)
    for i in list(o.active):o.cancel(i)
    while o.active:o.tick();time.sleep(.2)
    for r in o.rows('select role,msg from log'):print(r[0],r[1][-210:])
    print([tuple(x) for x in o.rows('select id,state from jobs')])
    o.db.close()
