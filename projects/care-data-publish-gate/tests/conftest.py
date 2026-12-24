from caregate.compile import OUT, compile_plan

if not OUT.exists():
    compile_plan()
