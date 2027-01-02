"""Small made-up messages for the traps, written here so each test shows what it sends."""

from orderpost import db, engine

NS = "http://schema.infor.com/InforOAGIS/2"


def xml(order="SO-9001", version=1, customer="C-101", site="NORTH", lines=None, created="2027-01-03T20:00:00Z"):
    lines = lines if lines is not None else [("SC-1L", "BTL", 10, 10, "3.90")]
    body = "".join(
        f"<Line><LineNumber>{n}</LineNumber><Item><ItemID><ID>{item}</ID></ItemID></Item>"
        f'<Quantity unitCode="{unit}">{ordered}</Quantity><ShippedQuantity unitCode="{unit}">{shipped}</ShippedQuantity>'
        f'<UnitPrice><Amount currencyID="USD">{price}</Amount></UnitPrice></Line>'
        for n, (item, unit, ordered, shipped, price) in enumerate(lines, 1)
    )
    return (
        f'<SyncSalesOrder xmlns="{NS}"><ApplicationArea><Sender><LogicalID>lid://demo.salesdesk.1</LogicalID>'
        f"</Sender><CreationDateTime>{created}</CreationDateTime><BODID>infor-nid:DEMO:100:{site}:{order}:0"
        f'?SalesOrder&amp;verb=Sync&amp;variationID={version}</BODID></ApplicationArea><DataArea><Sync/><SalesOrder><Header>'
        f'<DocumentID><ID accountingEntity="100" location="{site}" variationID="{version}">{order}</ID>'
        f"<RevisionID>0</RevisionID></DocumentID><CustomerParty><PartyIDs><ID>{customer}</ID></PartyIDs></CustomerParty>"
        f"<Status><Code>Open</Code></Status><CurrencyCode>USD</CurrencyCode></Header>{body}</SalesOrder></DataArea>"
        "</SyncSalesOrder>"
    ).encode()


def delivery(message_id="M-1", order="SO-9001", version=1, site="NORTH", at="2027-01-03T20:00:00Z", body=None, **kw):
    return {
        "message_id": message_id,
        "tenant": "DEMO",
        "accounting_entity": "100",
        "location": site,
        "document_type": "SalesOrder",
        "document_id": order,
        "variation_id": str(version),
        "received_at": at,
        "body": body if body is not None else xml(order, version, site=site, **kw),
    }


def send(conn, **kw):
    return engine.deliver(conn, delivery(**kw))


def fresh(path=":memory:"):
    return db.connect(path)


def balance(conn, account, order=None, site=None):
    """Debits minus credits in cents."""
    sql = "SELECT coalesce(sum(l.debit_cents - l.credit_cents), 0) FROM journal_line l"
    sql += " JOIN journal_entry e ON e.id = l.entry_id WHERE l.account = ?"
    args = [account]
    if order:
        sql += " AND e.order_id = ?"
        args.append(order)
    if site:
        sql += " AND e.location = ?"
        args.append(site)
    return conn.execute(sql, args).fetchone()[0]


def billed(conn, order="SO-9001", site=None):
    return balance(conn, "1100", order, site)


def entries(conn):
    return conn.execute("SELECT count(*) FROM journal_entry").fetchone()[0]
