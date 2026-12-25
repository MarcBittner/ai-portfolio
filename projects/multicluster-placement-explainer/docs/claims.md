# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "One cluster scores second best and is passed over because it shares a region with the winner." | internal/place/place.go:240 | live: eks-use1-a scored 70.3 and was not chosen
- "Code decides, the model rewords." | main.go:94 | go test ./... ok; live Why here? reply from a small model
- "Numbers and cluster names are checked." | internal/llm/llm.go:52 | go test ./internal/llm ok
- "A rejected cluster carries its rule." | internal/place/place.go:118 | go test ./internal/place ok; live ruled-out cards
- "A suggested change has been tried." | internal/place/place.go:286 | go test ./internal/place ok; live lower-replicas change
- "when a service asks for two or more clusters, each copy is sized so that the others still hold the requested replicas if one is lost" | internal/place/place.go:88 | go test ./internal/place ok

## Not run

- The Dockerfile image build.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
