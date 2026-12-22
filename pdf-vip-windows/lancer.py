import sys

if len(sys.argv) == 3 and sys.argv[1] == "--travail":
    import travail
    sys.exit(travail.principal(sys.argv[2]))
import app
sys.exit(app.main())
