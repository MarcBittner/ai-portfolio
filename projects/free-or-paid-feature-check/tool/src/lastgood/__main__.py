import sys

try:
    from lastgood.cli import main
except ModuleNotFoundError as e:
    if e.name != "lastgood.cli":
        raise
    print("lastgood: this copy has no command line, so nothing runs on your computer.", file=sys.stderr)
    sys.exit(2)

sys.exit(main())
