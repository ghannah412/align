"""Loaded by Python only inside a job's check (work.py sets PYTHONPATH).

Python's tempfile makes folders that only their owner may enter. The fence runs the check with fewer
rights than the owner, so a test could make such a folder and then not use it. Here folders get normal
rights instead. They sit in the job's own temp folder, which the fence already closes off.
"""
import os
_mkdir=os.mkdir
def mkdir(path,mode=0o777,**kw):return _mkdir(path,0o777 if mode==0o700 else mode,**kw)
os.mkdir=mkdir
