import sys, os, tempfile
os.environ["PDFVIP_TEST"]="1"; sys.path.insert(0,'pdf-vip-windows')
from PySide6.QtCore import *; from PySide6.QtTest import QTest; from PySide6.QtWidgets import QApplication
import app as A, moteur as m, tests_moteur as T
QStandardPaths.setTestModeEnabled(True); ap=A.preparer(sys.argv[:1]); A.NOM="PDF VIP test"; QSettings(A.NOM,A.NOM).clear()
f=A.Fenetre(); f.show(); f.resize(1360,860); src=os.path.join(tempfile.mkdtemp(),'a.pdf'); T.exemple(6).enregistrer(src); f.ouvrir_fichier(src); QTest.qWait(400)
v=f.o.vue; vp=v.viewport(); print('écran',ap.primaryScreen().geometry().getRect(),'fen',f.geometry().getRect(),'vue',vp.size().toTuple(),'accepte',vp.testAttribute(Qt.WA_AcceptTouchEvents))
TT=(QEvent.TouchBegin,QEvent.TouchUpdate,QEvent.TouchEnd,QEvent.TouchCancel)
class F(QObject):
    def eventFilter(s,o,e):
        if e.type() in TT: print('   ',type(o).__name__,o.objectName(),e.type().name,len(e.points()),[q.position().toTuple() for q in e.points()],flush=True)
        return False
flt=F(); ap.installEventFilter(flt)
o=v._toucher
f.mettre_outil('deplacer'); v.ajuster('largeur'); QTest.qWait(200); d=QTest.createTouchDevice(); z=v.zoom; t=lambda: QTest.touchEvent(vp,d)
for x in (400,200):
    z=v.zoom; print('--- x',x)
    t().press(0,QPoint(x,300),vp).press(1,QPoint(x+100,300),vp).commit(); QTest.qWait(30); print(v._doigts)
    for k in (1,2,3): t().move(0,QPoint(x-10*k,300),vp).move(1,QPoint(x+100+10*k,300),vp).commit(); QTest.qWait(30); print(v._doigts,v.zoom/z)
    t().release(0,QPoint(x-30,300),vp).release(1,QPoint(x+130,300),vp).commit(); QTest.qWait(30)
