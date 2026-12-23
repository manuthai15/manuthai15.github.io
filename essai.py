import sys
from PySide6.QtCore import *; from PySide6.QtGui import *; from PySide6.QtWidgets import *; from PySide6.QtTest import QTest
ap=QApplication(sys.argv); print(ap.platformName(), [ (s.geometry(), s.devicePixelRatio()) for s in ap.screens()])
T=(QEvent.TouchBegin,QEvent.TouchUpdate,QEvent.TouchEnd,QEvent.TouchCancel)
class V(QGraphicsView):
    def __init__(s): super().__init__(); s.setScene(QGraphicsScene(0,0,2000,2000)); s.viewport().setAttribute(Qt.WA_AcceptTouchEvents); s.n=[]
    def viewportEvent(s,e):
        if e.type() in T: s.n.append((e.type().name,len(e.points()))); e.accept(); return True
        return super().viewportEvent(e)
class F(QObject):
    def eventFilter(s,o,e):
        if e.type() in T: print('   filtre',type(o).__name__,e.type().name,len(e.points()),e.points()[0].globalPosition().toTuple())
        return False
flt=F(); ap.installEventFilter(flt)
def seq(nom,w,vp,v,d,xy):
    v.n.clear(); x,y=xy
    QTest.touchEvent(vp,d).press(0,QPoint(x,y),vp).press(1,QPoint(x+100,y),vp).commit(); QTest.qWait(30)
    QTest.touchEvent(vp,d).move(0,QPoint(x-20,y),vp).move(1,QPoint(x+120,y),vp).commit(); QTest.qWait(30)
    QTest.touchEvent(vp,d).release(0,QPoint(x-20,y),vp).release(1,QPoint(x+120,y),vp).commit(); QTest.qWait(30)
    print(nom,'actif',w.isActiveWindow(),'geo',w.geometry().getRect(),'reçu',v.n, flush=True)
d=QTest.createTouchDevice()
for taille in ((700,500),(1360,860)):
    w=QMainWindow(); v=V(); w.setCentralWidget(v); w.resize(*taille); w.show(); QTest.qWait(400)
    seq(f'{taille} dev avant',w,v.viewport(),v,d,(300,250))
    d2=QTest.createTouchDevice(); seq(f'{taille} dev après',w,v.viewport(),v,d2,(300,250))
    def keep(): 
        t=QTest.touchEvent(v.viewport(),d2); t.press(0,QPoint(300,250),v.viewport()); t.press(1,QPoint(400,250),v.viewport()); print('commit',t.commit()); QTest.qWait(30)
        t.move(0,QPoint(280,250),v.viewport()); t.move(1,QPoint(420,250),v.viewport()); t.commit(); QTest.qWait(30); t.release(0,QPoint(280,250),v.viewport()); t.release(1,QPoint(420,250),v.viewport()); t.commit(); QTest.qWait(30)
    v.n.clear(); keep(); print('objet gardé',v.n, flush=True); w.close()
