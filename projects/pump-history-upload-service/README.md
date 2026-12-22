# pump-history-upload-service

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pump-history-upload-service-demo.tanglement.dev

![upload queue with a dead-lettered batch above a care team report that flags missing records](docs/screenshot.png)

An insulin pump sends its history to a web application, and a care team reads a report built from it. The same records often arrive twice, a block can go missing, and new pump firmware can change the format. This service stores each record once, says what is missing, and holds back a batch it cannot read so that no figure is built on half of it. All patients and readings are invented.

## Try it

1. Press **Reset**. Leave **Patient** on `patient-101` and **Batch** on `Full day of history`, then press **Upload from pump**. The queue shows `Processed` with 292 under **New**, and the report shows time in range.
2. Press **Upload from pump** again. The second row shows 0 under **New** and 292 under **Already stored**. The report does not change.
3. Choose `patient-102` and `History with a missing block`, then **Upload from pump**. The report warns that 60 records are missing. Now send `Full day of history` for the same patient and the warning goes away.
4. Choose `patient-103` and `New firmware, mixed units`, then **Upload from pump**. The row reads `Dead letter` and names record 147. **View document** shows the upload as it arrived.
5. Press **Deploy parser v2**, then **Replay** on that row. The same document is processed and the report appears.

Visitors share the data, so press **Reset** if someone else has been here.

## Why it is built this way

- A record is identified by pump serial and sequence number, so sending history again is always safe. A record that comes back with a different value is flagged, never overwritten.
- A batch is stored whole or not at all. One unreadable record would otherwise leave a day that looks complete and is not.
- The upload is kept as it arrived, so a failed batch can be reproduced and replayed after a fix without asking the patient to send it again.
- Below 70 percent sensor coverage the report shows no percentages, because a time-in-range figure from a few hours misleads.

## Technical details

- C# and ASP.NET Core 8 REST API, documented at `/swagger`. A background worker processes the queue.
- PostgreSQL holds the queue and the pump records. The queue is a table claimed with `FOR UPDATE SKIP LOCKED`, standing in for a message bus, and keeps one pump's batches in order.
- LiteDB, an embedded document database, holds the raw uploads behind an interface that a Cosmos DB or MongoDB store could implement.
- [docs/design.md](docs/design.md) lists the requirements, the REST interface and the flow. Every requirement has an xUnit test with its id, and a test fails when the two lists differ. Unit tests cover the parsing and range rules; integration tests drive the API against a real PostgreSQL.
- One Docker image. It starts its own PostgreSQL unless `DATABASE_URL` is set. [deploy/chart](deploy/chart) is a Helm chart for Kubernetes with readiness and liveness probes. The live demo does not run on it.
- Not included: sign-in, patient consent and audit logging, a real message bus, and the pump's own transfer protocol. **Deploy parser v2** switches a rule on in the running service and stands in for shipping a fix. This is not a medical device.

```sh
docker build -t pump-history-upload-service . && docker run -p 8080:8080 pump-history-upload-service
```
