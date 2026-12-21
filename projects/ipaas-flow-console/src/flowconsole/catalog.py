"""Flow definitions, lookup tables and sample payloads. Configuration only; no logic."""

LOOKUPS = {
    "sku_to_item": {"TB-RED-01": "ITM-1001", "TB-BLUE-02": "ITM-1002", "FIG-FOX-07": "ITM-2007"},
    "country_iso3": {"US": "USA", "DE": "DEU", "GB": "GBR", "CA": "CAN"},
    "shipping_to_service": {"standard": "GND", "express": "NXT", "pickup": "PUP"},
    "country_to_warehouse": {"US": "WH-EAST", "CA": "WH-EAST", "DE": "WH-EU", "GB": "WH-EU"},
    "carrier_to_shop": {"DHL": "DHL Express", "UPS": "UPS", "DPD": "DPD"},
}

FLOWS = {
    "shop-order-to-erp": {
        "name": "Shop order to ERP sales order",
        "trigger": "Webhook",
        "source": "Shop platform",
        "target": "ERP sales API",
        "target_protocol": "REST",
        "dedupe_key": "id",
        "lines_from": "line_items",
        "mappings": [
            {"target": "ExternalRef", "source": "name", "transforms": ["trim", "upper"]},
            {"target": "CustomerName", "join": ["customer.first_name", "customer.last_name"]},
            {"target": "CustomerEmail", "source": "customer.email", "transforms": ["trim"]},
            {"target": "ShipCountry", "source": "shipping_address.country_code", "lookup": "country_iso3"},
            {"target": "ShipService", "source": "shipping_method", "lookup": "shipping_to_service"},
            {"target": "Currency", "source": "currency", "default": "USD", "transforms": ["upper"]},
            {"target": "TotalCents", "source": "total_price", "transforms": ["money_cents"]},
            {"target": "OrderDate", "source": "created_at", "transforms": ["date_iso"]},
        ],
        "line_mappings": [
            {"target": "ItemCode", "source": "sku", "lookup": "sku_to_item"},
            {"target": "Qty", "source": "quantity", "transforms": ["int"]},
            {"target": "UnitCents", "source": "price", "transforms": ["money_cents"]},
        ],
    },
    "erp-order-to-3pl": {
        "name": "Released ERP order to 3PL shipment request",
        "trigger": "ERP event",
        "source": "ERP",
        "target": "3PL warehouse service",
        "target_protocol": "SOAP",
        "soap_action": "CreateShipmentRequest",
        "dedupe_key": "ExternalRef",
        "lines_from": "lines",
        "mappings": [
            {"target": "Reference", "source": "ExternalRef"},
            {"target": "Warehouse", "source": "country", "lookup": "country_to_warehouse"},
            {"target": "Recipient", "source": "CustomerName", "transforms": ["trim"]},
            {"target": "ServiceLevel", "source": "ShipService"},
            {"target": "Notify", "source": "CustomerEmail", "required": False},
        ],
        "line_mappings": [
            {"target": "Sku", "source": "ItemCode"},
            {"target": "Quantity", "source": "Qty"},
        ],
    },
    "3pl-tracking-to-shop": {
        "name": "3PL tracking file to shop fulfillment",
        "trigger": "SFTP file",
        "source": "3PL SFTP drop",
        "target": "Shop fulfillment API",
        "target_protocol": "REST",
        "dedupe_key": "name",
        "mappings": [
            {"target": "order_name", "source": "order_ref", "transforms": ["trim", "upper"]},
            {"target": "tracking_number", "source": "tracking"},
            {"target": "tracking_company", "source": "carrier", "lookup": "carrier_to_shop"},
            {"target": "shipped_on", "source": "shipped_at", "transforms": ["date_iso"]},
        ],
    },
}

_ORDER = {
    "id": 7001001,
    "name": "#1042",
    "created_at": "2026-12-14T09:30:00-05:00",
    "currency": "usd",
    "total_price": "49.98",
    "shipping_method": "standard",
    "customer": {"first_name": "Mara", "last_name": "Linden", "email": "mara.linden@example.com"},
    "shipping_address": {"country_code": "US"},
    "line_items": [
        {"sku": "TB-RED-01", "quantity": "1", "price": "29.99"},
        {"sku": "FIG-FOX-07", "quantity": "1", "price": "19.99"},
    ],
}

SAMPLES = {
    "shop-ok": {"flow": "shop-order-to-erp", "label": "Clean order", "payload": _ORDER},
    "shop-unknown-sku": {
        "flow": "shop-order-to-erp",
        "label": "Order with a new product SKU",
        "payload": {
            **_ORDER,
            "id": 7001002,
            "name": "#1043",
            "line_items": [{"sku": "TB-GOLD-LTD", "quantity": "2", "price": "34.00"}],
            "total_price": "68.00",
        },
    },
    "shop-no-email": {
        "flow": "shop-order-to-erp",
        "label": "Order missing customer email",
        "payload": {**_ORDER, "id": 7001003, "name": "#1044", "customer": {"first_name": "Jo", "last_name": "Park"}},
    },
    "erp-ok": {
        "flow": "erp-order-to-3pl",
        "label": "Released order, US destination",
        "payload": {
            "ExternalRef": "#1042",
            "country": "US",
            "CustomerName": "Mara Linden",
            "CustomerEmail": "mara.linden@example.com",
            "ShipService": "GND",
            "lines": [{"ItemCode": "ITM-1001", "Qty": 1}, {"ItemCode": "ITM-2007", "Qty": 1}],
        },
    },
    "erp-unmapped-country": {
        "flow": "erp-order-to-3pl",
        "label": "Released order, destination without a warehouse",
        "payload": {
            "ExternalRef": "#1045",
            "country": "AU",
            "CustomerName": "Sam Ortiz",
            "ShipService": "NXT",
            "lines": [{"ItemCode": "ITM-1002", "Qty": 3}],
        },
    },
    "sftp-ok": {
        "flow": "3pl-tracking-to-shop",
        "label": "Nightly tracking file",
        "payload": {
            "name": "tracking_20261214.csv",
            "file": "order_ref,tracking,carrier,shipped_at\n#1042,1Z999AA10123456784,UPS,2026-12-15T08:10:00Z",
        },
    },
    "sftp-bad-date": {
        "flow": "3pl-tracking-to-shop",
        "label": "Tracking file with a malformed date",
        "payload": {
            "name": "tracking_20261215.csv",
            "file": "order_ref,tracking,carrier,shipped_at\n#1043,JD0140000123,DHL,15/12/2026",
        },
    },
}
