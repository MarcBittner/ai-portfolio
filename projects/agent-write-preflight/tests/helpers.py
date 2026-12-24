from importlib.resources import files

from preflight.exportxml import Record  # noqa: F401

SAMPLE = files("preflight") / "sample"


def record(table: str, sys_id: str, /, **values) -> str:
    from xml.sax.saxutils import escape

    fields = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in values.items())
    payload = f'<record_update table="{table}"><{table} action="INSERT_OR_UPDATE">{fields}<sys_id>{sys_id}</sys_id>' \
              f"</{table}></record_update>"
    return f"<sys_update_xml><action>INSERT_OR_UPDATE</action><name>{table}_{sys_id}</name>" \
           f"<payload><![CDATA[{payload}]]></payload></sys_update_xml>"


def export(*records: str) -> bytes:
    return ("<unload><sys_remote_update_set/>" + "".join(records) + "</unload>").encode()


def rule(name: str, table: str, when: str, script: str = "", query: str = "", ops=("update",), order: int = 100,
         **more) -> str:
    flags = {f"action_{op}": "true" for op in ops}
    return record("sys_script", "rule" + name.replace(" ", ""), name=name, collection=table, when=when,
                  script=script, filter_condition=query, order=order, advanced="true", active="true", **flags, **more)


def mail(name: str, table: str, **more) -> str:
    return record("sysevent_email_action", "mail" + name.replace(" ", ""), name=name, collection=table,
                  active="true", **more)
