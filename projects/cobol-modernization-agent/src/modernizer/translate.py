"""Deterministic COBOL-subset to Python translation: the fallback when no model draft passes the gate."""

from __future__ import annotations

import ast

from .cobol import parse


class _Wrap(ast.NodeTransformer):
    def visit_Constant(self, node):
        if isinstance(node.value, str):
            return node
        return ast.Call(ast.Name("Decimal"), [ast.Constant(str(node.value))], [])


def _expr(text: str) -> str:
    return ast.unparse(_Wrap().visit(ast.parse(text, mode="eval"))).strip()


def _emit(stmts, fields, depth):
    pad = "    " * depth
    out = []
    for s in stmts:
        if s.kind == "if":
            out.append(f"{pad}if {_expr(s.expr)}:")
            out += _emit(s.body, fields, depth + 1) or [pad + "    pass"]
            if s.other:
                out.append(f"{pad}else:")
                out += _emit(s.other, fields, depth + 1)
        else:
            places = fields[s.target].places
            step = "1" if not places else "0." + "0" * (places - 1) + "1"
            mode = "ROUND_HALF_UP" if s.rounded else "ROUND_DOWN"
            out.append(f'{pad}{s.target} = ({_expr(s.expr)}).quantize(Decimal("{step}"), rounding={mode})')
    return out


def translate(program: dict) -> str:
    fields, stmts = parse(program["source"])
    head = [f"def run({', '.join(program['inputs'])}):"]
    head += [f'    {n} = Decimal("{p.value or 0}")' for n, p in fields.items()
             if n not in program["inputs"] and not p.text]
    return "\n".join(head + _emit(stmts, fields, 1) + [f"    return {program['output']}"]) + "\n"
