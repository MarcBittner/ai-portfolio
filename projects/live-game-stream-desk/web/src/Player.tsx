import { useEffect, useRef, useState } from "react";
import { clock } from "./api";
import { attachGameStream } from "./sdk/gameStream";
import { type Play, scoreAt } from "./sdk/score";

export function Player({ url, startMs, plays, label }: { url: string; startMs: number; plays: Play[]; label: string }) {
  const video = useRef<HTMLVideoElement>(null);
  const [shown, setShown] = useState<number>();
  useEffect(() => {
    setShown(undefined);
    return attachGameStream(video.current!, url, { startMs, onTime: setShown });
  }, [url, startMs]);
  const score = scoreAt(plays, shown ?? 0);
  return (
    <div className="screen">
      <video ref={video} muted playsInline autoPlay controls aria-label="Game video" />
      <div className="bug" data-testid="score">
        <b>HAWKS {score.Hawks}</b> <b>OTTERS {score.Otters}</b> <span>{shown === undefined ? "--:--" : clock(shown)}</span>
      </div>
      <div className="flag">{label}</div>
    </div>
  );
}
