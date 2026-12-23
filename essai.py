p='pdf-vip-windows/tests_interface.py';s=open(p,encoding='utf8').read()
a="    def zoom_main():\n";assert a in s
s=s.replace(a,'''    from PySide6.QtCore import QObject, QEvent
    class Fi(QObject):
        def eventFilter(self, ob, e):
            if "Touch" in e.type().name: dire("   >", type(ob).__name__, e.type().name, len(e.points()), [q.position().toTuple() for q in e.points()])
            return False
    fi = Fi(); ap.installEventFilter(fi)
'''+a)
s=s.replace("        d = QTest.createTouchDevice(); z = v.zoom;",'''        d = QTest.createTouchDevice(); z = v.zoom; dire("   etat", d, f.isActiveWindow(), vp.isVisible(), vp.size().toTuple(), f.geometry().getRect(), ap.activeModalWidget(), ap.activePopupWidget(), ap.widgetAt(vp.mapToGlobal(QPoint(400,300))), vp.testAttribute(Qt.WA_AcceptTouchEvents));''')
s=s.replace('        import contextlib, tests_moteur, tests_outils\n        with contextlib.redirect_stdout(j):\n            ko = tests_moteur.tout() + tests_outils.tout()\n','        ko = 0\n')
s=s.replace("    def modifier():\n","    return ko\n    def modifier():\n",1)
open(p,'w',encoding='utf8').write(s)
