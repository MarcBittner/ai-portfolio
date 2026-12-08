"""The fixture codebase the agents read. Synthetic."""

BUGGY = '''def order_total(items, coupon=None):
    subtotal = sum(i["price"] * i["qty"] for i in items)
    return subtotal - coupon["amount"]
'''
FIXED = '''def order_total(items, coupon=None):
    subtotal = sum(i["price"] * i["qty"] for i in items)
    return subtotal - coupon["amount"] if coupon else subtotal
'''
TEST = '''from pricing import order_total
cart = [{"price": 20, "qty": 2}]
assert order_total(cart, {"amount": 5}) == 35, "coupon is not applied"
assert order_total(cart) == 40, "order without a coupon is wrong"
print("2 checks passed")
'''
EXPORTER = '''import pickle

def load_report(blob):
    return pickle.loads(blob)

def search(db, term):
    return db.execute("SELECT * FROM orders WHERE note LIKE '%" + term + "%'")
'''
SCAN = '''import ast
tree = ast.parse(open("exporter.py").read())
for node in ast.walk(tree):
    if isinstance(node, ast.Attribute) and node.attr == "loads" and getattr(node.value, "id", "") == "pickle":
        print(f"line {node.lineno}: pickle.loads on caller data")
    if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "execute" and node.args \\
            and isinstance(node.args[0], ast.BinOp):
        print(f"line {node.lineno}: SQL built by string concatenation")
'''
FILES = {"checkout/pricing.py": BUGGY, "reports/exporter.py": EXPORTER}
