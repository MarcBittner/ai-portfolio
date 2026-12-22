import { useCallback, useEffect, useState } from "react";
import { type Comparison, type Game, clock, request } from "./api";
import { Player } from "./Player";

const NETWORKS = [
  ["good", "Good signal"],
  ["crowded", "Crowded bleachers"],
  ["weak", "Weak signal"],
  ["lost", "No signal"],
] as const;
const RUNGS = ["720p", "480p", "240p"];

export function App() {
  const [id, setId] = useState<string>();
  const [game, setGame] = useState<Game>();
  const [error, setError] = useState("");
  const [clip, setClip] = useState<number>();
  const [table, setTable] = useState<Comparison>();

  const start = useCallback(async () => {
    setGame(undefined);
    setClip(undefined);
    setError("");
    setId((await request<{ id: string }>("/api/games", {})).id);
  }, []);

  const refresh = useCallback(async () => {
    if (!id) return;
    try {
      setGame(await request<Game>(`/api/games/${id}`));
    } catch (e) {
      if ((e as { status?: number }).status === 404) await start();
    }
  }, [id, start]);

  useEffect(() => {
    void start().catch((e) => setError(e.message));
  }, [start]);
  useEffect(() => {
    void refresh();
    const timer = setInterval(refresh, 1000);
    return () => clearInterval(timer);
  }, [refresh]);

  async function act(path: string, body: unknown) {
    try {
      setError("");
      await request(`/api/games/${id}/${path}`, body);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const last = game?.segments.filter((s) => !s.lost).at(-1);

  return (
    <main>
      <header>
        <h1>Will the family in the car park see this goal?</h1>
        <p>
          A youth soccer match filmed on a parent's phone: upload, ingest, live HLS playback, score overlay and highlight clips. Break the phone's
          network and watch what viewers and the support desk get. The match and teams are invented.
        </p>
        {game && (
          <p className={`verdict ${game.level}`} role="status">
            {game.headline}
          </p>
        )}
        {error && <p className="verdict bad">{error}</p>}
      </header>

      <div className="grid">
        <section>
          <h2>What viewers see</h2>
          {game && id ? (
            <Player
              url={game.ended ? `/vod/${id}.m3u8` : `/live/${id}.m3u8`}
              startMs={game.startMs}
              plays={game.plays}
              label={game.ended ? "REPLAY" : "LIVE"}
            />
          ) : (
            <p>Starting the game…</p>
          )}
          {game && (
            <dl className="numbers">
              <div>
                <dt>Picture quality now</dt>
                <dd>{last ? RUNGS[last.rung] : "–"}</dd>
              </div>
              <div>
                <dt>Upload delay</dt>
                <dd>{last ? `${(last.arrived - last.index * 2).toFixed(1)} s` : "–"}</dd>
              </div>
              <div>
                <dt>Game lost to viewers</dt>
                <dd data-testid="lost">{game.summary.lostSec} s</dd>
              </div>
            </dl>
          )}
        </section>

        <section>
          <h2>The filming phone</h2>
          <div className="row">
            {NETWORKS.map(([key, name]) => (
              <button
                key={key}
                aria-pressed={game?.network === key}
                disabled={!game || game.ended}
                onClick={() => act("network", { network: key, fixed: game?.fixed })}
              >
                {name}
              </button>
            ))}
          </div>
          <label>
            <input
              type="checkbox"
              checked={game ? !game.fixed : true}
              disabled={!game || game.ended}
              onChange={(e) => act("network", { network: game!.network, fixed: !e.target.checked })}
            />{" "}
            Adaptive quality: the phone sends a smaller picture to stay live
          </label>
          <div className="row">
            <button disabled={!game || game.ended} onClick={() => act("plays", { team: "Hawks" })}>
              Goal: Hawks
            </button>
            <button disabled={!game || game.ended} onClick={() => act("plays", { team: "Otters" })}>
              Goal: Otters
            </button>
            <button disabled={!game || game.ended} onClick={() => act("end", {})}>
              End game
            </button>
            <button onClick={() => start().catch((e) => setError(e.message))}>New game</button>
          </div>
          <h3>Last minute of uploads, 2 s per block</h3>
          <div className="strip" data-testid="strip">
            {game?.segments.map((s) => (
              <i key={s.index} className={s.lost ? "lost" : `r${s.rung}`} title={`${clock(s.index * 2)} ${s.lost ? "lost" : RUNGS[s.rung]}`} />
            ))}
          </div>
          <p className="key">
            <i className="r0" /> 720p <i className="r1" /> 480p <i className="r2" /> 240p <i className="lost" /> never arrived
          </p>

          <h3>Highlight clips</h3>
          {!game?.clips.length && <p>Press a Goal button. The clip runs from 8 s before the tap to 2 s after it.</p>}
          <ul>
            {game?.clips.map((c) => (
              <li key={c.n}>
                {c.team} goal at {clock(c.at)}{" "}
                {c.ready ? (
                  <button onClick={() => setClip(c.n)}>Play clip</button>
                ) : (
                  <em>{c.settled ? "nothing from this moment arrived" : "waiting for the phone to upload it"}</em>
                )}
                {c.ready && c.missingSec > 0 && <em> ({c.missingSec} s missing)</em>}
              </li>
            ))}
          </ul>
          {clip !== undefined && <video className="clip" key={`${id}-${clip}`} src={`/api/games/${id}/clips/${clip}`} controls autoPlay muted playsInline />}
        </section>
      </div>

      <div className="grid">
        <section>
          <h2>Support desk</h2>
          <h3>Tell the family</h3>
          <p data-testid="tell">{game?.tell}</p>
          <h3>What happened</h3>
          <ol className="log">
            {[...(game?.timeline ?? [])]
              .sort((a, b) => b.at - a.at)
              .slice(0, 8)
              .map((e, i) => (
                <li key={i}>
                  <b>{clock(e.at)}</b> {e.text}
                </li>
              ))}
          </ol>
          {!game?.timeline.length && <p>Nothing to report yet.</p>}
        </section>

        <section>
          <h2>Roadmap evidence: which sender design?</h2>
          <p>Both designs replay the same 90 seconds: good, crowded, weak, 8 s with no signal, good again.</p>
          <button onClick={() => request<Comparison>("/api/compare").then(setTable, (e) => setError(e.message))}>Compare sender designs</button>
          {table && (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th />
                    <th>Adaptive</th>
                    <th>Fixed 720p</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Game viewers never got</td>
                    <td>{table.adaptive.lostSec} s</td>
                    <td>{table.fixed.lostSec} s</td>
                  </tr>
                  <tr>
                    <td>Longest upload delay</td>
                    <td>{table.adaptive.worstDelay.toFixed(1)} s</td>
                    <td>{table.fixed.worstDelay.toFixed(1)} s</td>
                  </tr>
                  {table.ladder.map((r, i) => (
                    <tr key={r.name}>
                      <td>Delivered at {r.name}</td>
                      <td>{table.adaptive.shareSec[i]} s</td>
                      <td>{table.fixed.shareSec[i]} s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <h2>For product teams</h2>
          <p>This page plays the stream through one small TypeScript function, so another screen can add live video without knowing HLS:</p>
          <pre>{`attachGameStream(video, "/live/<game>.m3u8", {
  startMs,
  onTime: (gameSec) => drawScore(scoreAt(plays, gameSec)),
});`}</pre>
        </section>
      </div>
    </main>
  );
}
