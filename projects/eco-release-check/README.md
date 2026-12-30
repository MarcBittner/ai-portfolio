# Change release check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eco-release-check.demo.tanglement.ai)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)

An engineering change is released. Does the ERP system now build and buy the same thing?
This tool compares the released bill of materials and routing with the ERP records, lists the
open work and purchase orders still on the old revision, and holds the release until the records
match and every one of those orders has a decision.

**Live demo: [eco-release-check.demo.tanglement.ai](https://eco-release-check.demo.tanglement.ai)**

All parts, suppliers, orders and numbers are invented.

## Try it

1. Press **Take the tour**.
2. Seven differences are listed. Use **Update ERP** on one, or **Update all from engineering**.
3. Choose a decision for each of the three open orders. A release record appears.
4. Change a quantity in **ERP bill** and press **Check again**. The release is held.

## Run it

    pip install -e ".[dev]"
    PORT=8080 python -m eco_check
    pytest -q

Python standard library only. No database, and nothing typed is stored. The approved
manufacturer list and the open orders are fixed sample data; a real installation would read
them from the ERP and the product data system.
