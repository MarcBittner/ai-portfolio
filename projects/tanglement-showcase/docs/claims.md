# Claims

- "The site's numbers are stand-ins." | demo-site/src/components/sections/NetworkStatus.tsx:68 | local run: values changed; the page carries its own "simulated" note
- "The limit: the quotes, uptime and compliance lines on the page are draft copy, not facts." | demo-site/src/components/sections/TrustIndicators.tsx:39 | nothing in the folder backs them
- "The waitlist checks the address on the server." | demo-site/src/app/api/waitlist/route.ts:20 | POST "nope" got 400
- "The file tool has no outside dependency." | code/git-encrypt/main.go:307 | go build; encrypt and decrypt round trip with a P-256 key
- "A badly formed email is refused before anything is stored." | demo-site/src/app/api/waitlist/route.ts:26 | POST got 400

## Run
Local: npm install and npm run dev on Node 22, Try it steps 1 to 5 in a browser. git-encrypt on a temporary folder.

## Not run
The waitlist with a database. The Docker files.

## Pictures
Pending.
