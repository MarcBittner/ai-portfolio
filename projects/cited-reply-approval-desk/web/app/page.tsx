import Desk from "./Desk";

export default function Page() {
  return (
    <main>
      <h1>Checked replies</h1>
      <p>
        An AI drafts a support reply. Code checks every sentence against the help pages. A person approves it, and only then is it
        queued to send.
      </p>
      <p className="note">
        All data is made up (a booking app that does not exist). No real AI model is called: ready-written drafts stand in, two of
        them wrong on purpose. Nothing is really sent.
      </p>
      <Desk />
    </main>
  );
}
