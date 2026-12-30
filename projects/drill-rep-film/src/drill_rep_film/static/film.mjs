// A film is { duration, label, seek(t), draw(ctx, w, h) }. The sample is drawn by code; a real one is a <video>.
export const SAMPLE_SCORES = {
  'serve-receive': [[3, []], [2, ['early']], [3, []], [1, ['early', 'feet']], [0, ['early']], [2, ['angle']]],
  'form-shooting': [[1, []], [1, []], [0, ['elbow']], [1, []], [0, ['elbow', 'follow']], [1, []]],
};

const REP_S = 4;

function arc(a, b, lift, u) {
  return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u - lift * 4 * u * (1 - u)];
}

function ball(ctx, [x, y], color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, 9, 0, 7);
  ctx.fill();
}

function athlete(ctx, x, y, reach, pass) {
  ctx.strokeStyle = '#f4f1ea';
  ctx.lineWidth = 7;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(x - 12, y + 34);
  ctx.lineTo(x, y + 8);
  ctx.lineTo(x + 12, y + 34);
  ctx.moveTo(x, y + 8);
  ctx.lineTo(x, y - 20);
  if (pass) ctx.lineTo(x + 24, y - 4 - 4 * reach);
  else ctx.lineTo(x + 8 + 20 * reach, y - 8 - 24 * reach);
  ctx.stroke();
  ctx.fillStyle = '#f4f1ea';
  ctx.beginPath();
  ctx.arc(x, y - 32, 10, 0, 7);
  ctx.fill();
}

export function sampleFilm(drill) {
  const scores = SAMPLE_SCORES[drill];
  let now = 0;
  return {
    duration: REP_S * scores.length,
    label: 'Sample film (drawn by code, not a real athlete)',
    seek: async (t) => { now = t; },
    draw(ctx, w, h) {
      ctx.save();
      ctx.scale(w / 320, h / 180);
      ctx.fillStyle = '#1f5b4a';
      ctx.fillRect(0, 0, 320, 180);
      ctx.fillStyle = '#a8743f';
      ctx.fillRect(0, 140, 320, 40);
      const i = Math.min(scores.length - 1, Math.floor(now / REP_S));
      const local = now - i * REP_S;
      const points = scores[i][0];
      const moving = local > 0.8 && local < 3;
      const step = moving ? Math.sin(((local - 0.8) / 2.2) * Math.PI) : 0;
      const x = 90 + 22 * step;
      let pos = null;
      if (drill === 'form-shooting') {
        ctx.fillStyle = '#e8e4da';
        ctx.fillRect(276, 30, 6, 110);
        ctx.fillStyle = '#e0632f';
        ctx.fillRect(246, 62, 30, 5);
        const end = points ? [260, 100] : [222, 132];
        if (moving) pos = local < 1.5 ? [x + 20, 110 - 50 * (local - 0.8)] : arc([x + 20, 75], end, 70, (local - 1.5) / 1.5);
      } else {
        ctx.fillStyle = '#e8e4da';
        ctx.fillRect(196, 60, 4, 80);
        ctx.strokeStyle = '#f2c14e';
        ctx.lineWidth = 2;
        ctx.strokeRect(128, 138, 40, 8);
        const end = [[300, 30], [40, 140], [100, 140], [148, 140]][points];
        if (moving) pos = local < 1.8 ? arc([310, 40], [x + 28, 102], 30, local - 0.8) : arc([x + 28, 102], end, 55, (local - 1.8) / 1.2);
      }
      athlete(ctx, x, 112, step, drill === 'serve-receive');
      if (pos) ball(ctx, pos, drill === 'form-shooting' ? '#e0632f' : '#f7e27a');
      ctx.fillStyle = '#f4f1ea';
      ctx.font = '11px sans-serif';
      ctx.fillText(`SAMPLE  ${now.toFixed(1)} s`, 8, 16);
      ctx.restore();
    },
  };
}

export async function videoFilm(file) {
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  video.preload = 'auto';
  const url = URL.createObjectURL(file);
  await new Promise((resolve, reject) => {
    video.onloadeddata = resolve;
    video.onloadedmetadata = () => setTimeout(resolve, 1500);
    video.onerror = () => reject(new Error('This browser cannot play that video. Try an MP4 or MOV from the camera.'));
    video.src = url;
    video.load();
  });
  if (!Number.isFinite(video.duration) || video.duration <= 0) throw new Error('The length of that video cannot be read. Try one recorded with the camera app.');
  if (video.duration > 120) throw new Error('Keep a set under 2 minutes; that video is longer.');
  return {
    duration: video.duration,
    label: 'Your film (it stays on this phone)',
    video,
    seek(t) {
      return new Promise((resolve) => {
        const done = () => { video.onseeked = null; clearTimeout(timer); resolve(); };
        const timer = setTimeout(done, 1500);
        video.onseeked = done;
        video.currentTime = Math.min(t, video.duration - 0.01);
      });
    },
    draw(ctx, w, h) {
      const k = Math.min(w / (video.videoWidth || w), h / (video.videoHeight || h));
      const dw = (video.videoWidth || w) * k;
      const dh = (video.videoHeight || h) * k;
      ctx.fillStyle = '#000';
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(video, (w - dw) / 2, (h - dh) / 2, dw, dh);
    },
    close: () => URL.revokeObjectURL(url),
  };
}
