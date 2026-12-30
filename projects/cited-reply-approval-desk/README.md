# Checked replies: a support desk

An AI drafts a support reply. Code checks every sentence against the help pages, a person approves it, and only then is
it queued to send.

**Live demo: [cited-reply-approval-desk-demo.tanglement.dev](https://cited-reply-approval-desk-demo.tanglement.dev)**

All data is made up. No real AI model is called: ready-written drafts stand in, two of them wrong on purpose.

## What it shows

- The draft streams in (server-sent events) and ends as structured output.
- Each sentence must be backed by a help page: numbers, promises, yes/no direction and word overlap are checked.
- A person can edit and re-check. The server checks again before anything is queued.
- Approval publishes an event: retries, a dead-letter list, and a second copy that is ignored.

## Stack

C# and ASP.NET Core 8, Next.js 14 (App Router, static export) with React and TypeScript, xUnit, Docker.

## Limits

- The checks match words and numbers. A sentence that keeps the words but changes the meaning can pass, so a person
  approves every reply.
- The queue is in memory, not Azure Service Bus or RabbitMQ. There is no database.
- The front end is a static export, so it has no Server Actions.

## Run

    docker build -t replydesk . && docker run -p 8080:8080 replydesk
    dotnet test tests/ReplyDesk.Tests/ReplyDesk.Tests.csproj
