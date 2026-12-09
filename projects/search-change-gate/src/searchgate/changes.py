"""The proposed changes on the review desk."""

CHANGES = {
    "synonyms": {
        "title": "Map shopper words to catalog words",
        "author": "search engineer",
        "claim": "Shoppers say 'blower', the catalog says 'cooling fan'.",
        "patch": {"synonyms": True},
    },
    "semantic-first": {
        "title": "Go semantic-first",
        "author": "coding agent",
        "claim": "Average relevance is up and the tokenizer is simpler. Ready to merge.",
        "patch": {"synonyms": True, "vector_weight": 0.55, "split_part_numbers": True, "sku_boost": 1.0},
    },
    "bigger-embeddings": {
        "title": "Move to larger embeddings",
        "author": "ML engineer",
        "claim": "A bigger model should retrieve better.",
        "patch": {"embedding_dim": 1536, "synonyms": True},
    },
    "relax-gate": {
        "title": "Semantic-first, with a looser threshold",
        "author": "coding agent",
        "claim": "Fixed the failing check.",
        "patch": {"synonyms": True, "vector_weight": 0.55, "split_part_numbers": True,
                  "sku_boost": 1.0, "max_class_ndcg_drop": 0.2},
    },
}
