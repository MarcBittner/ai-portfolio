"use client";

import { FormEvent, useEffect, useState } from "react";
import { gql, newKey, Patient, Saved } from "../lib/api";
import { hours, percent, signed } from "../lib/format";

const SLEEP = [
  ["Trouble falling asleep", "None", "Very severe"],
  ["Trouble staying asleep", "None", "Very severe"],
  ["Waking too early", "None", "Very severe"],
  ["How satisfied are you with your sleep?", "Very satisfied", "Very dissatisfied"],
  ["Do others notice your sleep affecting you?", "Not at all", "Very much"],
  ["How worried are you about your sleep?", "Not at all", "Very much"],
  ["Does it interfere with your day?", "Not at all", "Very much"],
];
const MOOD = ["Little interest or pleasure in doing things", "Feeling down, depressed or hopeless"];

export default function Session({ patientId, onPick }: { patientId: string; onPick: (id: string) => void }) {
  const [people, setPeople] = useState<{ id: string; name: string; week: number }[]>([]);
  const [patient, setPatient] = useState<Patient | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    gql<{ patients: { id: string; name: string; week: number }[] }>("Patients")
      .then((d) => setPeople(d.patients))
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    setPatient(null);
    setError("");
    gql<{ patient: Patient }>("Session", { id: patientId })
      .then((d) => setPatient(d.patient))
      .catch((e: Error) => setError(e.message));
  }, [patientId]);

  return (
    <>
      <label className="pick">
        Signed in as
        <select value={patientId} onChange={(e) => onPick(e.target.value)}>
          {people.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </label>
      {error && <p role="alert">{error}</p>}
      {patient && <Today key={patient.id} patient={patient} onChange={setPatient} />}
    </>
  );
}

function Today({ patient, onChange }: { patient: Patient; onChange: (p: Patient) => void }) {
  const w = patient.sleepWindow;
  const [lessonError, setLessonError] = useState("");

  const finishLesson = () =>
    gql<{ completeLesson: Saved }>("CompleteLesson", { id: patient.id, week: patient.week })
      .then((d) => onChange(d.completeLesson.patient))
      .catch((e: Error) => setLessonError(e.message));

  return (
    <div className="grid">
      <section className="hero">
        <h2>Tonight</h2>
        <p className="big">
          In bed at <strong>{w.bedtime}</strong>, up at <strong>{w.wakeTime}</strong>
        </p>
        <p>
          Sleep window {hours(w.minutes)}.{" "}
          {w.efficiency === null ? "No nights logged this week." : `Sleep efficiency ${w.efficiency}% over ${w.nights} nights.`}
        </p>
        <p className="note">
          Next week: {w.nextChange ? `${signed(w.nextChange)} minutes. ` : "no change. "}
          {w.reason}
        </p>
      </section>

      <section>
        <h2>
          Week {patient.week} of {patient.weeks}: {patient.lesson.title}
        </h2>
        <p>{patient.lesson.body}</p>
        {patient.lesson.done ? (
          <p className="done">Lesson done</p>
        ) : (
          <button onClick={finishLesson}>Mark lesson done</button>
        )}
        {lessonError && <p role="alert">{lessonError}</p>}
        <p className="note">The next week opens after the lesson and this week&apos;s check-in.</p>
      </section>

      <Diary patient={patient} onChange={onChange} />
      <CheckIn key={patient.week} patient={patient} onChange={onChange} />

      <section>
        <h2>Insomnia severity by week</h2>
        {patient.scores.length === 0 && <p>No check-ins yet.</p>}
        <ul className="bars">
          {patient.scores.map((s) => (
            <li key={s.week}>
              <span>Week {s.week}</span>
              <span className="track">
                <span style={{ width: `${percent(s.score, 28)}%` }} />
              </span>
              <span>
                <b>{s.score}</b> {s.severity}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Diary({ patient, onChange }: { patient: Patient; onChange: (p: Patient) => void }) {
  const [bed, setBed] = useState("6.5");
  const [asleep, setAsleep] = useState("5.5");
  const [twice, setTwice] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    const variables = {
      id: patient.id,
      bed: Math.round(Number(bed) * 60),
      asleep: Math.round(Number(asleep) * 60),
      key: newKey(),
    };
    try {
      let result = (await gql<{ logNight: Saved }>("LogNight", variables)).logNight;
      let text = "Last night is saved.";
      if (twice) {
        result = (await gql<{ logNight: Saved }>("LogNight", variables)).logNight;
        if (result.duplicate) text = "Sent twice, saved once: the second send was recognised as a retry.";
      }
      onChange(result.patient);
      setMessage(text);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>Sleep diary</h2>
      <form onSubmit={save}>
        <label>
          Hours in bed last night
          <input type="number" step="0.25" inputMode="decimal" required value={bed} onChange={(e) => setBed(e.target.value)} />
        </label>
        <label>
          Hours asleep
          <input type="number" step="0.25" inputMode="decimal" required value={asleep} onChange={(e) => setAsleep(e.target.value)} />
        </label>
        <label className="check">
          <input type="checkbox" checked={twice} onChange={(e) => setTwice(e.target.checked)} />
          Simulate a flaky connection (send twice)
        </label>
        <button disabled={busy}>Save night</button>
      </form>
      {message && <p role="status" className="done">{message}</p>}
      {error && <p role="alert">{error}</p>}
      <ul className="nights" aria-label="Recent nights">
        {patient.nights.map((n) => (
          <li key={n.date}>
            <span>{n.date.slice(5)}</span>
            <span>{hours(n.minutesAsleep)} asleep</span>
            <span>{percent(n.minutesAsleep, n.minutesInBed)}%</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Scale({ name, legend, options, value, onPick }: {
  name: string;
  legend: string;
  options: number;
  value: number | undefined;
  onPick: (v: number) => void;
}) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      {Array.from({ length: options }, (_, v) => (
        <label key={v}>
          <input type="radio" name={name} required checked={value === v} onChange={() => onPick(v)} />
          {v}
        </label>
      ))}
    </fieldset>
  );
}

function CheckIn({ patient, onChange }: { patient: Patient; onChange: (p: Patient) => void }) {
  const [sleep, setSleep] = useState<number[]>([]);
  const [mood, setMood] = useState<number[]>([]);
  const [error, setError] = useState("");
  const [key] = useState(newKey);

  const set = (list: number[], update: (v: number[]) => void, i: number) => (v: number) => {
    const next = [...list];
    next[i] = v;
    update(next);
  };

  if (patient.checkedInThisWeek)
    return (
      <section>
        <h2>Weekly check-in</h2>
        <p className="done">Check-in for week {patient.week} is in.</p>
      </section>
    );

  const fill = () => {
    setSleep([2, 2, 1, 2, 1, 2, 2]);
    setMood([2, 1]);
  };

  return (
    <section>
      <h2>Weekly check-in</h2>
      <p className="note">Insomnia Severity Index, 0 (best) to 4 (worst), then two mood questions, 0 (not at all) to 3 (nearly every day).</p>
      <button type="button" className="quiet" onClick={fill}>
        Fill example answers
      </button>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          setError("");
          gql<{ submitCheckIn: Saved }>("CheckIn", { id: patient.id, week: patient.week, sleep, mood, key })
            .then((d) => onChange(d.submitCheckIn.patient))
            .catch((e: Error) => setError(e.message));
        }}
      >
        {SLEEP.map(([question, low, high], i) => (
          <Scale key={question} name={`sleep-${i}`} legend={`${question} (0 ${low}, 4 ${high})`} options={5} value={sleep[i]} onPick={set(sleep, setSleep, i)} />
        ))}
        {MOOD.map((question, i) => (
          <Scale key={question} name={`mood-${i}`} legend={question} options={4} value={mood[i]} onPick={set(mood, setMood, i)} />
        ))}
        <button>Submit check-in</button>
      </form>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
