# occasion-wear-search

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://occasion-wear-search-demo.tanglement.dev

![search results for a beach wedding dress](docs/screenshot.png)

A shopper says "a romantic dress for a beach wedding in Ibiza" and expects pieces she can buy, not a list of items that happen to share a word. The team behind that search also has to change the ranking often, for example to favour one store, without quietly making results worse. This demo does both: it ranks for the description and the shopper, and it checks each ranking change against a fixed set of queries. All products, brands, stores and shoppers are invented.

## Try it

1. The page opens on the beach wedding search. The **also searching** chip shows the words added for the occasion, and the bar on each card shows why it ranked.
2. Set **Shopper** to **Dee: buys for nights out**. Her history appears, and **Velvet Party Slip** enters the results.
3. Type `cheaper` under **Refine** and press **Refine**. An **up to $189** chip appears and every dress is within it.
4. Drag **Store boost** to 0.60 and press **Check relevance**. It reads **Gate failed**: pushing one store costs more relevance than allowed.
5. Click any query in the table to see its results with your settings.

**Write a stylist note** asks a small language model for two sentences about the items shown. It can take a few seconds.

## Why it is built this way

- Keyword search finds exact words and meaning search finds paraphrases, so the score mixes both and shows each part. On this small catalog the mix is about as relevant as either one alone; the report shows that rather than assuming it helps.
- Limits such as price, type and "no floral" are filters, not hints. A ranked result never breaks what the shopper said.
- Store boost and brand variety sit on top of relevance, and the gate refuses a change that drops relevance by more than 0.02. Shopper taste is left out of the gate, because relevance here is judged for a visitor with no history.
- The model writes only the note, and code checks it: it may name only items shown, at their real prices. A note that fails, or a model that is down, gives a plain template, and the screen says which you are reading.

## Technical details

- Python 3.11 and FastAPI. One page of plain JavaScript.
- BM25 written here, plus all-MiniLM-L6-v2 (quantized ONNX, CPU) for embeddings. A short table of occasion words expands the query.
- Taste is similarity to the shopper's past items plus brand affinity. Variety is a penalty for repeating a brand.
- Evaluation: NDCG@6 on 20 queries whose labels are set by hand on each product and never indexed. Also brand variety, share of the catalog shown and latency. The numbers describe this invented catalog of 68 items only.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint for the note.
- Tests cover query parsing, filters, taste, boost, the gate and the note check, using the real embedding model.
- Not included: images, a trained recommender, social features, a vector database, accounts.

```sh
docker build -t occasion-wear-search . && docker run -p 8080:8080 occasion-wear-search
```
