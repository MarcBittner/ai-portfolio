"""A six-person firm small enough to work out every answer by hand."""

FILES = {
    "users.csv": """user_id,name,employee_id,sso_id,status
ann,Ann,e1,ann@firm.example,active
bob,Bob,e2,bob@firm.example,active
cat,Cat,e3,cat@firm.example,active
svc,Connector,,,active
""",
    "groups.csv": """group,member
DEAL,u:ann
DEAL,u:bob
LATERALS,u:cat
SCREEN,g:LATERALS
EVERYONE,g:DEAL
EVERYONE,g:LATERALS
""",
    "security.csv": """object_id,type,parent,name,default_security,entries
WS-1,workspace,,Matter one,public,
D-1,document,WS-1,Letter,inherit,
WS-2,workspace,,Matter two,private,g:DEAL=read; u:svc=read
D-2,document,WS-2,Note,inherit,
""",
    "walls.csv": """wall_id,workspace,kind,members,active_from
W-1,WS-1,exclude,g:SCREEN,2026-03-01T00:00:00Z
""",
    "directory.csv": """employee_id,upn,status,app_assigned
e1,ann@firm.example,active,yes
e2,bob@firm.example,active,yes
e3,cat@firm.example,active,yes
""",
    "accounts.csv": """name_id,dms_user,status
ann@firm.example,ann,active
bob@firm.example,bob,active
cat@firm.example,cat,active
""",
    "index.csv": """doc_id,status,default_security,entries,exclude,only,copied_at
D-1,ready,public,,g:SCREEN,,2026-03-02T00:00:00Z
D-2,ready,private,g:DEAL=read; u:svc=read,,,2026-03-02T00:00:00Z
""",
    "library_groups.csv": """group,user_id
DEAL,ann
DEAL,bob
LATERALS,cat
SCREEN,cat
EVERYONE,ann
EVERYONE,bob
EVERYONE,cat
""",
    "connector.json": """{
  "service_user": "svc",
  "scope": ["WS-1", "WS-2"],
  "expand_nested_groups": true,
  "permission_sync_hours": 4,
  "full_library": {"documents": 1800000, "page_size": 100, "requests_per_minute": 120},
  "exported_at": "2026-03-03T00:00:00Z"
}
""",
    "sync.jsonl": "",
}


def firm(**changes):
    """changes: users=[(old, new), ...] keyed by the file name before the dot."""
    files = dict(FILES)
    for stem, swaps in changes.items():
        name = next(n for n in files if n.split(".")[0] == stem)
        for old, new in swaps:
            assert old in files[name] or old == "", (name, old)
            files[name] = files[name].replace(old, new, 1) if old else files[name] + new
    return files
