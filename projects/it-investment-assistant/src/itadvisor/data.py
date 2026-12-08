"""Synthetic, fictional exports for one mid-size distributor: an inventory sheet, app settings files and an
infrastructure state dump. Dependencies are not listed in one place; they are recovered from the last two."""
# ruff: noqa: E501

INVENTORY_CSV = """id,kind,name,description,annual_cost_usd,change_cost_usd,support_ends,objective
web-store,application,Web storefront,Customer facing online shop where buyers browse and place orders,120000,60000,2029-06-30,digital-sales
mobile-app,application,Mobile ordering app,Phone app that lets field buyers reorder stock,90000,45000,2028-12-31,digital-sales
order-api,service,Order service,Accepts and tracks customer orders,150000,80000,2028-03-31,
payment-gw,service,Payment connector,Charges customer credit cards through the processor,70000,40000,2027-02-28,
auth-svc,service,Sign-in service,Logins passwords and single sign-on for staff and customers,60000,35000,2029-01-31,
erp-core,application,ERP,Finance general ledger purchasing and inventory accounting,420000,300000,2026-06-30,back-office-efficiency
crm-main,application,Sales CRM,Accounts pipeline and sales activity tracking,180000,70000,2028-09-30,customer-insight
crm-legacy,application,Old contact manager,Contacts pipeline and sales activity tracking for one regional team,65000,20000,2026-09-30,
warehouse-wms,application,Warehouse management,Picking packing and shipping in the warehouses,210000,150000,2027-04-30,supply-chain
bi-reports,application,Reporting dashboards,Management reports and charts on revenue and margin,95000,50000,2029-05-31,customer-insight
fax-server,server,Fax server,Sends and receives purchase orders by fax,18000,2000,2024-01-31,
orders-db,database,Orders database,PostgreSQL store of orders and line items,80000,55000,2026-11-30,
erp-db,database,ERP database,Oracle database behind finance and inventory,260000,180000,2027-01-31,
crm-db,database,CRM database,Customer account records,40000,25000,2029-02-28,
msg-bus,queue,Message queue,RabbitMQ broker that passes events between systems,30000,25000,2028-07-31,
warehouse-lake,database,Analytics warehouse,Columnar store feeding management reporting,110000,60000,2029-08-31,
"""

SETTINGS = """# settings export: one section per system
[web-store]
ORDER_API_URL=https://order-api:8443/v1
AUTH_ISSUER=https://auth-svc/oidc
[mobile-app]
API_BASE=https://order-api:8443/v1
OIDC=https://auth-svc/oidc
[order-api]
DATABASE_URL=postgres://orders-db:5432/orders
BROKER=amqp://msg-bus:5672
PAYMENTS=https://payment-gw/charge
[payment-gw]
LEDGER_DB=postgres://orders-db:5432/payments
[erp-core]
JDBC=jdbc:oracle:thin:@erp-db:1521/ERP
EVENTS=amqp://msg-bus:5672
[crm-main]
DB=postgres://crm-db:5432/crm
SSO=https://auth-svc/saml
[crm-legacy]
DB=postgres://crm-db:5432/contacts_old
[warehouse-wms]
INBOUND=amqp://msg-bus:5672/picks
STOCK_FEED=https://erp-core/stock
[bi-reports]
WAREHOUSE=duckdb://warehouse-lake/marts
"""

STATE_JSON = """{"resources": [
 {"id": "warehouse-lake", "depends_on": ["erp-db", "orders-db", "crm-db"]},
 {"id": "fax-server", "depends_on": []},
 {"id": "auth-svc", "depends_on": ["crm-db"]}
]}"""

TODAY = "2026-12-01"

OBJECTIVES = {
    "digital-sales": "Grow online and mobile sales",
    "supply-chain": "Ship faster with fewer errors",
    "customer-insight": "Know customers and margin",
    "back-office-efficiency": "Close the books faster",
}


def exports() -> dict:
    return {"inventory_csv": INVENTORY_CSV, "settings": SETTINGS, "state_json": STATE_JSON}
