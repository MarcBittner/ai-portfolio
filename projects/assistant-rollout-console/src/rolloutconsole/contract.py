"""Breaking-change check between two GraphQL schemas, so an API change is reviewed before a client breaks."""
from graphql import (
    GraphQLEnumType,
    GraphQLInputObjectType,
    GraphQLNonNull,
    GraphQLObjectType,
    Undefined,
    build_schema,
)


def _fields(t):
    return t.fields if isinstance(t, GraphQLObjectType | GraphQLInputObjectType) else {}


def diff(old_sdl: str, new_sdl: str) -> dict:
    old, new = build_schema(old_sdl), build_schema(new_sdl)
    breaking: list[str] = []
    safe: list[str] = []
    for name, ot in old.type_map.items():
        if name.startswith("__"):
            continue
        nt = new.type_map.get(name)
        if nt is None:
            breaking.append(f"type {name} was removed")
            continue
        if type(ot) is not type(nt):
            breaking.append(f"type {name} changed kind")
            continue
        for fname, of in _fields(ot).items():
            nf = _fields(nt).get(fname)
            if nf is None:
                breaking.append(f"{name}.{fname} was removed")
                continue
            if str(of.type) != str(nf.type):
                breaking.append(f"{name}.{fname} changed type {of.type} -> {nf.type}")
            for an, oa in getattr(of, "args", {}).items():
                na = nf.args.get(an)
                if na is None:
                    breaking.append(f"{name}.{fname}({an}) argument was removed")
                elif str(oa.type) != str(na.type):
                    breaking.append(f"{name}.{fname}({an}) changed type {oa.type} -> {na.type}")
            for an, na in getattr(nf, "args", {}).items():
                if an not in getattr(of, "args", {}):
                    required = isinstance(na.type, GraphQLNonNull) and na.default_value is Undefined
                    (breaking if required else safe).append(
                        f"{name}.{fname}({an}) new {'required' if required else 'optional'} argument")
        for fname in _fields(nt):
            if fname not in _fields(ot):
                f = _fields(nt)[fname]
                req = isinstance(nt, GraphQLInputObjectType) and isinstance(f.type, GraphQLNonNull)
                (breaking if req else safe).append(f"{name}.{fname} was added" + (" as required input" if req else ""))
        if isinstance(ot, GraphQLEnumType):
            for v in ot.values:
                if v not in nt.values:
                    breaking.append(f"enum {name} lost value {v}")
    for name in new.type_map:
        if not name.startswith("__") and name not in old.type_map:
            safe.append(f"type {name} was added")
    return {"breaking": breaking, "safe": safe, "ok": not breaking}

