"""Two parsers for the same pages. `legacy` is the shape of the code being refactored: a fresh soup per field,
repeated full-tree searches, string-typed numbers. `fast` parses once, restricts the tree and does one pass."""
import json

from bs4 import BeautifulSoup, SoupStrainer


def legacy(html: str) -> list[dict]:
    names = [e.get_text() for e in BeautifulSoup(html, "html.parser").find_all("h3", class_="name")]
    prices = [e.get_text() for e in BeautifulSoup(html, "html.parser").find_all("span", class_="price")]
    stocks = [e.get_text() for e in BeautifulSoup(html, "html.parser").find_all("span", class_="stock")]
    skus = [e["data-sku"] for e in BeautifulSoup(html, "html.parser").find_all("div", class_="item")]
    if not skus:
        data = json.loads(BeautifulSoup(html, "html.parser").find("script", id="data").get_text())
        return [{**x, "price": float(x["price"])} for x in data]
    return [
        {"sku": skus[i], "name": names[i], "price": float(prices[i].replace("$", "")), "stock": stocks[i]}
        for i in range(len(skus))
    ]


_ONLY = SoupStrainer(["div", "script"])


def fast(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser", parse_only=_ONLY)
    out = []
    for div in soup.find_all("div", class_="item"):
        kids = {c.get("class", [""])[0]: c.get_text() for c in div.find_all(["h3", "span"])}
        out.append(
            {"sku": div["data-sku"], "name": kids["name"], "price": float(kids["price"][1:]), "stock": kids["stock"]}
        )
    if out:
        return out
    tag = soup.find("script", id="data")
    return json.loads(tag.get_text()) if tag else []
