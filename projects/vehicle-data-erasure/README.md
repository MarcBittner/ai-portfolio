# vehicle-data-erasure

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://vehicle-data-erasure-demo.tanglement.dev

![a completed erasure request after a car sale](docs/screenshot.png)

When a car is sold, or its owner asks to be forgotten, their trips, voice commands and phone keys sit in many separate systems, including backups that cannot be edited. This demo erases them everywhere, checks each system again to prove it, and gives a receipt only when every check passes. All people, vehicles and data are invented.

## Try it

1. Press **Reset sample data**. Choose Owner **Dana Ortiz**, Request **Vehicle sold: erase previous owner**, and press **Run request**. Every store reads *verified*, a receipt appears, and the new owner Sam Lee keeps his records.
2. Press **Reset sample data**. In the *Data stores* table set the **Behaviour** of *voice-transcripts* to **offline**. Choose **Delete all my data** and press **Run request**. The request is *waiting*, there is no receipt, and the backup key is *held*.
3. Set that store back to **works** and press **Retry request 1**. The request completes and the receipt appears.
4. Set the **Behaviour** of *marketing-profile* to **says done, keeps data**, choose Owner **Priya Nair** and press **Run request**. The re-read catches it: *store said done, but records still readable: 1*.
5. Under *Design review for a new data store*, press **Review design** to see four problems. Press **Load corrected design**, then **Review design**: it passes.

## Why it is built this way

- The service reads each store again after erasing. A success reply from another system is not proof.
- Trips and voice recordings are encrypted with a separate key for each owner and vehicle. Destroying the key erases the copies in a write-once backup that nobody can edit.
- The key is destroyed last, after every other store is verified, so a stalled request can still be finished.
- Charging bills and safety events are kept for a stated reason, with the owner and vehicle removed. The privacy standard requires that reason in writing.

## Technical details

- Go 1.22, standard library only. A JSON API served by `net/http`, AES-256-GCM from `crypto`, and one HTML page embedded in the binary.
- `service.go` runs requests and verification, `standard.go` holds the five rules, `world.go` holds the stores and sample data.
- Routes: `GET /api/state`, `POST /api/requests`, `POST /api/requests/{id}/retry`, `POST /api/stores/{name}/fault`, `POST /api/review`, `POST /api/reset`, `GET /health`.
- Tests cover the sale case, key destruction against the backup, an offline store and retry, a store that keeps data, the copy request, the five rules and the HTTP status codes. CI runs `gofmt`, `go vet` and `go test -race`.
- Not included: the stores are in memory and not real databases, keys are not held in a key service, there is no sign-in, and visitors share one data set that resets on restart. The receipt is a hash of the result, not a signature.

```sh
docker build -t vehicle-data-erasure . && docker run -p 8080:8080 vehicle-data-erasure
```
