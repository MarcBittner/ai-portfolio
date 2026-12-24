"""What a statement reads and writes, worked out by eye first."""
import pytest

from switchoff.sql import scan


def rw(text):
    s = scan(text)
    return s.reads, s.writes


@pytest.mark.parametrize("text, reads, writes", [
    ("SELECT * FROM dw.fact_sales", {"dw.fact_sales"}, set()),
    ("select a.x from [dw].[Fact Sales] a join DW.Dim_Date d on a.k = d.k", {"dw.fact sales", "dw.dim_date"}, set()),
    ("SELECT * FROM orders", {"dbo.orders"}, set()),
    ("SELECT * FROM erp.dw.orders", {"dw.orders"}, set()),
    # An old-style comma list, a hint, and an alias.
    ("SELECT 1 FROM dw.a x WITH (NOLOCK), dw.b AS y, dw.c WHERE x.i = y.i", {"dw.a", "dw.b", "dw.c"}, set()),
    # Commas in the select list or in a function are not tables.
    ("SELECT a, b, COALESCE(c, d) FROM dw.a GROUP BY a, b ORDER BY a, b", {"dw.a"}, set()),
    # A name in a comment or a string is not a read.
    ("SELECT 'from dw.no' /* join dw.no /* nested */ from dw.no */ FROM dw.yes -- from dw.no", {"dw.yes"}, set()),
    ("SELECT 'it''s from dw.no' FROM dw.yes", {"dw.yes"}, set()),
    # A common table expression is not a table, also when it has a column list.
    ("WITH t (a) AS (SELECT a FROM dw.a), u AS (SELECT * FROM t JOIN dw.b ON 1=1) SELECT * FROM u", {"dw.a", "dw.b"}, set()),
    ("SELECT * FROM (SELECT * FROM dw.a) q CROSS APPLY dbo.split(q.x) s", {"dw.a"}, set()),
    ("SELECT * FROM dw.a WHERE x IS DISTINCT FROM y", {"dw.a"}, set()),
    ("INSERT INTO mart.m (a, b) SELECT a, b FROM dw.a", {"dw.a"}, {"mart.m"}),
    ("INSERT mart.m SELECT * FROM dw.a UNION ALL SELECT * FROM dw.b", {"dw.a", "dw.b"}, {"mart.m"}),
    ("SELECT * INTO mart.m FROM dw.a", {"dw.a"}, {"mart.m"}),
    ("TRUNCATE TABLE mart.m", set(), {"mart.m"}),
    ("DELETE FROM mart.m WHERE d < 3", set(), {"mart.m"}),
    ("DELETE m FROM mart.m m JOIN dw.a a ON a.i = m.i", {"dw.a"}, {"mart.m"}),
    # UPDATE of an alias writes the table behind the alias.
    ("UPDATE m SET x = a.x FROM mart.m m JOIN dw.a a ON a.i = m.i", {"dw.a"}, {"mart.m"}),
    ("UPDATE mart.m SET x = 1", set(), {"mart.m"}),
    ("MERGE INTO dw.dim_c AS t USING stg.c AS s ON t.i = s.i WHEN MATCHED THEN UPDATE SET t.x = s.x "
     "WHEN NOT MATCHED THEN INSERT (i, x) VALUES (s.i, s.x);", {"stg.c"}, {"dw.dim_c"}),
    # Temporary tables stay inside the job.
    ("SELECT * INTO #t FROM dw.a; INSERT INTO mart.m SELECT * FROM #t", {"dw.a"}, {"mart.m"}),
    ("CREATE VIEW mart.v AS SELECT * FROM dw.a", {"dw.a"}, {"mart.v"}),
    ("CREATE OR ALTER VIEW mart.v AS (SELECT * FROM dw.a)", {"dw.a"}, {"mart.v"}),
    ("SELECT * FROM a.b.c.d", {"c.d"}, set()),
])
def test_reads_and_writes(text, reads, writes):
    assert rw(text) == (reads, writes)


@pytest.mark.parametrize("text, blind", [
    ("EXEC sp_executesql @sql", True), ("EXEC (@sql)", True), ("EXECUTE('select 1 from ' + @t)", True),
    ("SELECT 'open", True), ("SELECT 1 FROM dw.a /* open", True), ("EXEC dbo.load_sales @d = 1", False), ("SELECT 1", False),
])
def test_says_when_it_cannot_see(text, blind):
    assert scan(text).blind is blind


def test_a_called_procedure_is_named():
    assert scan("EXEC dbo.Load_Sales @d = 1; EXEC load_stock").calls == {"load_sales", "load_stock"}


def test_constructs_that_need_work():
    s = scan("SELECT TOP 5 ISNULL(a, 0), CONVERT(varchar, d, 112) FROM dw.a WITH (NOLOCK) CROSS APPLY f(a) x "
             "WHERE b = 'cursor for xml path'")
    assert s.constructs == {"top", "isnull", "convert_style", "nolock", "apply"}
    walk = "DECLARE c CURSOR FOR SELECT i FROM dw.a; WHILE @@FETCH_STATUS = 0 FETCH NEXT FROM c INTO @i"
    assert scan(walk).constructs == {"cursor", "loop"}
    assert scan("SELECT CONVERT(date, d) FROM dw.a").constructs == set()
    assert scan("SELECT (SELECT ',' + x FROM dw.a FOR XML PATH('')) y FROM dw.b").constructs == {"for_xml"}
