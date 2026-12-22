import Hls from "hls.js";

export interface GameStreamOptions {
  startMs: number;
  /** Called with the game second currently on screen. */
  onTime: (gameSec: number) => void;
}

/** Attaches a live or replay game stream to a video element and returns a function that detaches it. */
export function attachGameStream(video: HTMLVideoElement, url: string, { startMs, onTime }: GameStreamOptions): () => void {
  let hls: Hls | undefined;
  if (Hls.isSupported()) {
    hls = new Hls({ liveSyncDurationCount: 2, liveMaxLatencyDurationCount: 5 });
    hls.on(Hls.Events.ERROR, (_, data) => {
      if (!data.fatal) return;
      if (data.type === Hls.ErrorTypes.MEDIA_ERROR) hls?.recoverMediaError();
      else setTimeout(() => hls?.loadSource(url), 2000);
    });
    hls.loadSource(url);
    hls.attachMedia(video);
  } else {
    video.src = url;
  }
  const timer = setInterval(() => {
    // Native HLS (iOS Safari) reports the programme date through getStartDate.
    const native = video as HTMLVideoElement & { getStartDate?: () => Date };
    const shown = hls ? hls.playingDate?.getTime() : (native.getStartDate?.().getTime() ?? NaN) + video.currentTime * 1000;
    if (shown && Number.isFinite(shown)) onTime((shown - startMs) / 1000);
  }, 250);
  void video.play().catch(() => undefined);
  return () => {
    clearInterval(timer);
    hls?.destroy();
    video.removeAttribute("src");
  };
}
