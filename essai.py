import sys, os
os.environ["PDFVIP_TEST"]="1"; os.chdir('pdf-vip-windows'); sys.path.insert(0,'.')
from PySide6.QtCore import *; import app as A, tests_interface as TI, vue
TT=(QEvent.TouchBegin,QEvent.TouchUpdate,QEvent.TouchEnd,QEvent.TouchCancel)
class F(QObject):
    def eventFilter(s,o,e):
        if e.type() in TT: print('   ',type(o).__name__,o.objectName(),e.type().name,len(e.points()),[q.position().toTuple() for q in e.points()],flush=True)
        return False
flt=F(); p=A.preparer
def prep(a): ap=p(a); ap.installEventFilter(flt); return ap
A.preparer=prep
z=vue.Vue.mettre_zoom
def mz(s,v,*a): print('    zoom',round(v,3),a,flush=True); return z(s,v,*a)
vue.Vue.mettre_zoom=mz
def dire(*a):
    print(*a,flush=True)
    if 'modifier' in str(a): os._exit(0)
TI.parcours(dire)
