import type { Exchange, Look, Step } from "../lib/types";
import { chat, chatWithoutYes, log, pretty, role } from "../lib/text";

export function Who({ name }: { name: string }) {
  return <span className={`who ${role(name)}`}>{name}</span>;
}

function Raw({ x }: { x: Exchange }) {
  return (
    <div className="raw">
      <pre>
        {`${x.method} ${x.path}\n`}
        {Object.entries(x.headers ?? {}).map(([k, v]) => `${k}: ${v}\n`).join("")}
        {x.body ? `\n${pretty(x.body)}` : ""}
      </pre>
      <pre>
        {`${x.status}\n`}
        {x.etag ? `ETag: ${x.etag}\n` : ""}
        {x.answer ? `\n${pretty(x.answer)}` : "\n(no body)"}
      </pre>
    </div>
  );
}

export function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="steps">
      {steps.map((s) => (
        <li key={s.n} className={s.together ? "together" : ""}>
          <div className="line">
            <Who name={s.who} />
            <strong>{s.summary}</strong>
            <span className="status">answered {s.exchange.status}</span>
            {s.together && <span className="note">at the same moment</span>}
          </div>
          {s.with && s.with.length > 0 && <div className="with">{s.with.join(" · ")}</div>}
          <details>
            <summary>Raw request and answer</summary>
            {s.mail && (
              <>
                <p className="small">First the code was read from the test mailbox:</p>
                <Raw x={s.mail} />
              </>
            )}
            <Raw x={s.exchange} />
          </details>
        </li>
      ))}
    </ol>
  );
}

export function Looks({ looks }: { looks: Look[] }) {
  return (
    <div className="looks">
      {[...looks].sort((a, b) => Number(chatWithoutYes(b)) - Number(chatWithoutYes(a))).map((l) => (
        <div key={l.subject}>
          <p>
            <Who name={l.subject} /> A fresh read by the customer&apos;s server: <strong>{chat(l)}</strong>. The service&apos;s own event list:
          </p>
          {chatWithoutYes(l) && <p className="note">There is no yes (consent.approved) in the list of {l.subject}.</p>}
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Event</th><th>By</th><th>Details</th></tr>
              </thead>
              <tbody>
                {log(l).map((e, i) => (
                  <tr key={i} className={e.type === "consent.approved" ? "yes" : ""}>
                    <td><code>{e.type}</code></td>
                    <td>{e.by}</td>
                    <td><code>{e.about}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <details>
            <summary>Raw requests and answers</summary>
            <Raw x={l.read} />
            <Raw x={l.events} />
          </details>
        </div>
      ))}
    </div>
  );
}
