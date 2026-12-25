"""Writes data/tasks.json. All requests are invented developer requests from healthcare supply chain teams."""
import json
from pathlib import Path

T = []


def add(kind, prompt, check):
    n = sum(t["kind"] == kind for t in T) + 1
    T.append({"id": f"{kind}-{n}", "kind": kind, "split": "dev" if n % 2 else "test", "prompt": prompt, "check": check})


def label(kind, prompt, *ok):
    add(kind, prompt, {"type": "label", "ok": list(ok)})


def num(kind, prompt, value):
    add(kind, prompt, {"type": "number", "value": value})


def js(kind, prompt, value):
    add(kind, prompt, {"type": "json", "value": value})


def po(text, sku, qty, uom):
    js("po-extract", f'Return only JSON with keys sku (string), qty (integer), uom (string: EA, BX or CS) for this purchase order note: "{text}"', {"sku": sku, "qty": qty, "uom": uom})


po("Please ship 12 BX of item GLV-4410 to dock 3.", "GLV-4410", 12, "BX")
po("Need 4 cases, part no. SYR-0902, same address as last time.", "SYR-0902", 4, "CS")
po("Reorder: qty 250 each, catalog CTH-7781. Ignore the old quote of 200.", "CTH-7781", 250, "EA")
po("We asked for 6 boxes of MSK-1200 but make it two more than that.", "MSK-1200", 8, "BX")
po("DRP-3305: a dozen cases. PO ref 88-1002.", "DRP-3305", 12, "CS")
po("Cancel the 10 EA of SUT-5001 and send 3 BX of SUT-5002 instead.", "SUT-5002", 3, "BX")

Q = "Answer with one word, either auth, data, timeout or config. Classify this integration ticket: "
label("ticket-triage", Q + '"401 Unauthorized since we rotated the API key."', "auth")
label("ticket-triage", Q + '"The request to the item master hangs and fails after 30 seconds."', "timeout")
label("ticket-triage", Q + '"Unit of measure column has CS in rows where EA was ordered."', "data")
label("ticket-triage", Q + '"Staging points at the production queue URL."', "config")
label("ticket-triage", Q + '"Calls succeed for admins but vendor users get 403."', "auth")
label("ticket-triage", Q + '"The job only fails on nights when the supplier endpoint takes over a minute to answer; the client gives up."', "timeout")

U = "Answer with the number only. "
num("uom-math", U + "A case holds 10 boxes and a box holds 100 gloves. How many gloves are in 3 cases?", 3000)
num("uom-math", U + "A box of syringes has 50 units and costs 12 dollars. What do 400 syringes cost in dollars?", 96)
num("uom-math", U + "A case is 12 boxes of 25. A ward uses 90 units a day. How many whole cases must be ordered to cover 14 days?", 5)
num("uom-math", U + "A pallet is 48 cases, a case is 8 boxes, a box is 20 units. 2 pallets arrive and 3 cases are returned. How many units remain?", 14880)
num("uom-math", U + "Contract price is 80 dollars a case of 40. A 15 percent discount applies above 10 cases. What is the total in dollars for 12 cases?", 816)
num("uom-math", U + "Stock is 1,150 units. Usage is 85 a day. Lead time is 9 days and safety stock is 3 days of usage. How many units above the reorder point is the stock?", 130)

C = "Answer with what the Java code prints, nothing else.\n```java\n"
num("java-read", C + "int q = 7 / 2 * 4;\nSystem.out.println(q);\n```", 12)
num("java-read", C + "var m = new java.util.HashMap<String,Integer>();\nm.merge(\"a\", 2, Integer::sum);\nm.merge(\"a\", 5, Integer::sum);\nSystem.out.println(m.get(\"a\"));\n```", 7)
num("java-read", C + "int t = 0;\nfor (int i = 1; i <= 6; i++) { if (i % 2 == 0) continue; t += i * i; }\nSystem.out.println(t);\n```", 35)
label("java-read", C + "Integer a = 127, b = 127, c = 128, d = 128;\nSystem.out.println((a == b) + \",\" + (c == d));\n```", "true,false")
num("java-read", C + "var xs = java.util.List.of(5, 3, 9, 1);\nSystem.out.println(xs.stream().sorted().skip(1).limit(2).mapToInt(x -> x).sum());\n```", 8)
label("java-read", C + "String s = \"PO-1\";\nString u = s;\ns += \"0\";\nSystem.out.println(u + \" \" + s);\n```", "po-1 po-10")

M = "Answer with the version number only. "
label("maven-resolve", M + "A pom.xml declares jackson-databind 2.15.2 directly and a dependency brings in 2.17.0 transitively. Which version does Maven use?", "2.15.2")
label("maven-resolve", M + "Module dependencyManagement pins guava to 32.1.3-jre. A transitive dependency asks for 33.0.0-jre. Which version does Maven use?", "32.1.3-jre")
label("maven-resolve", M + "Two dependencies at the same depth bring slf4j-api: the first declared brings 1.7.36, the second brings 2.0.9. Which version does Maven use?", "1.7.36")
label("maven-resolve", M + "commons-io 2.11.0 arrives at depth 3 and commons-io 2.8.0 arrives at depth 2. No dependencyManagement. Which version does Maven use?", "2.8.0")
label("maven-resolve", M + "A parent pom manages junit at 5.9.0, the child pom manages junit at 5.10.1, and the child declares junit without a version. Which version does Maven use?", "5.10.1")
label("maven-resolve", M + "dependencyManagement imports BOM A (netty 4.1.90) and then BOM B (netty 4.1.100). Nothing else manages netty. Which version does Maven use?", "4.1.90")

S = "Table orders(id integer, vendor text, status text, total real, created text as YYYY-MM-DD). Write one SQLite query and return only the SQL. "


def sql(prompt, answer):
    add("sql", S + prompt, {"type": "sql", "answer": answer})


sql("Count the orders with status 'open'.", "select count(*) from orders where status='open'")
sql("Sum of total per vendor, highest first. Columns: vendor, sum.", "select vendor, sum(total) from orders group by vendor order by 2 desc")
sql("Vendors with more than 2 open orders. One column: vendor.", "select vendor from orders where status='open' group by vendor having count(*)>2")
sql("The id of the largest order of each vendor. Columns: vendor, id. Order by vendor.", "select vendor, id from orders o where total=(select max(total) from orders where vendor=o.vendor) order by vendor")
sql("Vendors that have no cancelled order. One column, ordered by vendor.", "select distinct vendor from orders where vendor not in (select vendor from orders where status='cancelled') order by vendor")
sql("For each month (YYYY-MM) the share of orders that are cancelled, from 0 to 1. Columns: month, share. Order by month.", "select substr(created,1,7), avg(status='cancelled') from orders group by 1 order by 1")

R = "Return only a Python regular expression, without quotes or slashes, that must match the whole string. "


def rx(prompt, yes, no):
    add("regex", R + prompt, {"type": "regex", "yes": yes, "no": no})


rx("A SKU: three capital letters, a hyphen, four digits.", ["GLV-4410", "SYR-0001"], ["GL-4410", "glv-4410", "GLV-44101"])
rx("A purchase order number: PO- then 6 digits.", ["PO-000123"], ["PO-12345", "PO000123", "po-000123"])
rx("A GTIN-14: exactly 14 digits, the first not zero.", ["10012345678902"], ["00012345678905", "1001234567890", "1001234567890a"])
rx("A lot code: L, then a year from 2020 to 2029, then a hyphen, then 2 to 4 capital letters or digits.", ["L2024-A1", "L2029-ZZ99"], ["L2030-A1", "L2024-A", "L2024-ABCDE", "2024-A1"])
rx("A price with no leading zeros (except a single 0 before the point) and exactly two decimals.", ["0.50", "12.00", "1200.99"], ["012.00", "12.0", "12", ".50"])
rx("A vendor id: V followed by 5 digits, where the digits are not all the same.", ["V12345", "V11112"], ["V11111", "V00000", "V1234", "v12345"])

P = "Answer yes or no only. "
label("contract-rule", P + "Rule: a substitute item is allowed if it is in the same category. The order line is category gloves and the substitute is category gloves. Allowed?", "yes")
label("contract-rule", P + "Rule: orders over 5000 dollars need a second approver unless the vendor is on contract. Order: 7200 dollars, vendor not on contract, one approver. May it be sent?", "no")
label("contract-rule", P + "Rule: a recalled lot is blocked. An expired item is blocked unless it is for training. Item: not recalled, expired, for training. Blocked?", "no")
label("contract-rule", P + "Rule: a vendor rep may enter a site if credentials are current AND (the visit is scheduled OR a manager signs), but never with an expired TB test. Credentials current, not scheduled, manager signed, TB test expired yesterday. May enter?", "no")
label("contract-rule", P + "Rule: rebate applies if quarterly spend is at least 20000 and returns are under 2 percent of spend. Spend 25000, returns 450. Does the rebate apply?", "yes")
label("contract-rule", P + "Rule: tier price applies from 100 cases per calendar quarter, counting only delivered and not returned cases; cancelled lines never count. Ordered 130, cancelled 20, delivered 110, returned 15. Does the tier price apply?", "no")

Path(__file__).parent.parent.joinpath("data/tasks.json").write_text(json.dumps(T, indent=1) + "\n")
print(len(T))
