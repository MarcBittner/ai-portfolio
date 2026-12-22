# Search.Unavailable: search index cannot be written
The search indexer is its own queue subscriber, so an index outage does not stop payment, shipping or email. The order is missing from search until the message is redriven.
What to do: confirm the index is healthy, then redrive the search-index dead-letter message. Indexing the same order twice overwrites one document.
