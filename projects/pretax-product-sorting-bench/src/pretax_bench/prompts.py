"""The exact text each call was given. The recorder sends it and the page shows it."""


def product_text(product):
    return f"Department: {product['department']}\nProduct: {product['name']}\nShop text: {product['text']}"


def passage_text(passage):
    body = passage["text"]
    if passage.get("question"):
        body = f"Question: {passage['question']}\nAnswer: {body}"
    return f"[{passage['id']}] {passage['source']}\n{body}"


def message(product, given, passages):
    if not given:
        return product_text(product)
    return "\n\n".join([passage_text(passages[i]) for i in given] + [product_text(product)])
