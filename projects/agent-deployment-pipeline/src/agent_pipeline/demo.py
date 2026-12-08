from .checks import assess
from .plan import rank
from .repos import REPOS, get_repo

for rid in REPOS:
    f = get_repo(rid)
    a = assess(f)
    print(f"{rid}: score {a['score']}, deploy {'ready for approval' if a['deploy_ready'] else 'waiting'}")
    for r in rank(f):
        flag = f"BLOCKED (blast {r['blast']} > 12)" if r["blocked"] else f"blast {r['blast']}"
        print(f"  [{r['severity']}] {r['check']}: {r['cause']} ({flag})")
