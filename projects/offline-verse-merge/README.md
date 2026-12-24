# Offline Verse Merge

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://offline-verse-merge-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.26](https://img.shields.io/badge/Go-1.26-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Bible translation teams work for weeks without a connection, then upload the same chapter.
This server joins their work verse by verse, stops where two people wrote different words, and
lets a chapter go to print only when every verse is decided and checked.

**Live demo: [offline-verse-merge-demo.tanglement.dev](https://offline-verse-merge-demo.tanglement.dev)**

The project, the devices and the wording of the chapter are invented.

![Ruth 1 from two devices beside the server's text](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/offline-verse-merge/docs/screenshot.png)

## Try it

1. Look at **Ruth 1**. Two devices started from revision 12, and both rewrote 1:5 and 1:8-9. The line on top says what a plain file sync would destroy.
2. Under **Town laptop** press **Send**. Under **Village tablet** press **Send on a bad link**. The link drops after three pieces, and the text stays at revision 13.
3. Press **Resume**. Only the missing pieces travel. Verse 1:12 is taken, 1:21 and 1:22 stay although the file lacks them, and two passages wait for a person.
4. At 1:5 press **Take the text from the village tablet**. At 1:8-9 press **Write it myself**, delete a verse number and press **Save this wording**. The server refuses, because a verse would vanish. Press **Cancel**, then **Keep the server's text**.
5. Press **Mark 7 verses checked**, then **Release revision 15**. **Download USFM** gives the frozen file.

## Screens

| Screen | What it does |
|---|---|
| Ruth 1 | Both devices, the server's text and what still blocks print, with each changed verse side by side |
| Your own files | Merges three USFM texts you paste, edit or open, takes your decisions, and gives the merged file |

**Requests this page made**, at the foot of each screen, lists the API calls behind every click.

## Why it is built this way

- **The verse is the smallest unit.** The merge compares both sides with the revision they started from. It never mixes words inside a verse, because the result would be a sentence nobody wrote.
- **Joined verses are merged as a group.** When one side writes 8-9 and the other edits 9, the two are compared together. So verse 9 cannot be printed twice or lost.
- **A gap is not a deletion.** A file that ends early, or holds a verse number without words, cannot remove a verse. The receipt names what was kept.
- **Sending twice is safe.** An upload's id comes from its device, its starting revision and its checksum. A device that lost the answer sends again, and gets the first receipt back.
- **A check belongs to a wording.** It is stored with a checksum of the verse. New words lose the check, and the old words get it back.

![Two passages with two wordings, and the choices for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/offline-verse-merge/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser acting as two devices] -->|pieces with an offset| A[Go HTTP API]
  B -->|decisions, checks, release| A
  O[Your own files] -->|three texts, not stored| A
  A --> P[USFM parser] --> M[Verse merge]
  M --> S[Store: one transaction per step]
  S --> D[(SQLite)]
```

## Stack

| Layer | Choice |
|---|---|
| API | Go 1.26, standard library `net/http` |
| Data | SQLite through `modernc.org/sqlite`, no C code |
| Screen | Plain HTML, CSS and JavaScript, built into the binary |
| Tests | `go test` with the race detector, fixed cases, random pairs of edits, and a fuzz target |
| Image | Multi-stage Docker build on a distroless base, for amd64 and arm64 |

## Run it

Needs Go 1.26, or Docker.

```bash
go run ./cmd/versemerge        # http://localhost:8080
go test ./...
go test ./internal/usfm -fuzz FuzzParse -fuzztime 30s

docker build -t offline-verse-merge .
docker run -p 8080:8080 offline-verse-merge
```

## Technical details

- **API:** every address, status code and a cut upload done by hand with `curl` are in [docs/api.md](docs/api.md).
- **Two people at once:** every step is one transaction. A decision, check or release names the revision the person read. If the text has moved on, the answer is 409.
- **Privacy:** each browser gets its own practice copy, deleted after six hours without a visit once the next request arrives. Texts under **Your own files** are never stored.
- **Restart:** the database lives in the temporary folder. If that folder is gone, the practice copy starts from the sample again and the page says so.
- **Limits:** 64 KB per practice upload, 1 MB per opened file. Twelve uploads per practice copy.
- **Tests:** one test merges 5,000 random pairs of edits and checks that no verse vanishes, none repeats, and every changed line is in the result or in a conflict.
- **Not included:** sign-in and roles, mapping between different verse numberings, USX files, and the typesetting itself. The server cannot tell if a chapter's last verse was never drafted.
