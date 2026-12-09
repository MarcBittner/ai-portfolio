"""Guided requests. Written to read like a ticket, not a form."""

SAMPLES = [
    {"id": "messy", "title": "Cart pricing API (rushed ticket)",
     "text": "Hey platform, the checkout team needs a new service called cart-pricing. The mobile apps call it so it has to be "
             "public, around 400 rps at peak, 2 cores and 4 GB each. We want 99.9% but just one replica to keep it cheap. "
             "Use the latest image, and there's a partner API key in an env var for now."},
    {"id": "gpu", "title": "GPU reranker (over quota)",
     "text": "ml-ranking team: please set up a service named feed-reranker, internal only, 400 rps, 8 cores, 32 GB and 2 GPUs per pod. "
             "Leadership wants 99.99%. It needs privileged access to read the host filesystem for model weights."},
    {"id": "clean", "title": "Suggest index (follows the road)",
     "text": "search team, new service named suggest-index, internal only, 99.9%, 300 requests per second, 1 core, 2 GB, "
             "secrets from the secrets manager."},
]
