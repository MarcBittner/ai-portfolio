"""Pre-merge check: every route that accepts a password must carry a bot check."""
import ast

SOURCES = {
    "web_auth.py": '''@router.post("/api/web/login")
@bot_check(provider="browser")
async def web_login(body: Credentials): ...
''',
    "mobile_auth.py": '''@router.post("/api/mobile/login")
async def mobile_login(body: Credentials): ...

@router.post("/api/mobile/recover")
async def mobile_recover(body: Credentials): ...
''',
    "partner_auth.py": '''@router.post("/api/partner/token")
@bot_check(provider="signed_client")
async def partner_token(body: Credentials): ...
''',
}


def fixed(sources: dict[str, str]) -> dict[str, str]:
    mobile = sources["mobile_auth.py"].replace("\nasync def", '\n@bot_check(provider="app_attestation")\nasync def')
    return {**sources, "mobile_auth.py": mobile}


def _name(node: ast.expr) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    return getattr(target, "id", getattr(target, "attr", ""))


def check(sources: dict[str, str]) -> list[str]:
    """Routes whose handler takes Credentials and has no @bot_check decorator."""
    missing = []
    for filename, code in sources.items():
        for fn in ast.walk(ast.parse(code)):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            takes_password = any(getattr(a.annotation, "id", "") == "Credentials" for a in fn.args.args)
            if takes_password and "bot_check" not in [_name(d) for d in fn.decorator_list]:
                missing.append(f"{filename}:{fn.lineno} {fn.name}")
    return missing
