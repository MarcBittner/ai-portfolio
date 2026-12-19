import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import EmojiEventsIcon from "@mui/icons-material/EmojiEvents";
import RadioButtonUncheckedIcon from "@mui/icons-material/RadioButtonUnchecked";
import SendIcon from "@mui/icons-material/Send";
import StopIcon from "@mui/icons-material/Stop";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardActionArea from "@mui/material/CardActionArea";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import IconButton from "@mui/material/IconButton";
import LinearProgress from "@mui/material/LinearProgress";
import Skeleton from "@mui/material/Skeleton";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid2";
import { useEffect, useRef, useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";
import { useCacheHit } from "../components/hooks";
import { useAppDispatch, useAppSelector } from "../store";
import { useFinishCallMutation, usePersonasQuery, useRestartCallMutation } from "../store/api";
import { ui } from "../store/slices";
import { runTurn, stopStream } from "../store/streams";
import type { Persona, PracticeResult, ScoreItem } from "../types";

export const moodLabel = (m: number) => (m < 35 ? "Guarded" : m < 60 ? "Neutral" : "Open");

function Bubble({ who, name, text, caret }: { who: "seller" | "buyer"; name: string; text: string; caret?: boolean }) {
  const me = who === "seller";
  return (
    <Box sx={{ alignSelf: me ? "flex-end" : "flex-start", maxWidth: { xs: "92%", sm: "78%" } }} data-who={who}>
      <Typography variant="caption" color="text.secondary" sx={{ display: "block", textAlign: me ? "right" : "left", mb: 0.25 }}>
        {name}
      </Typography>
      <Box sx={{ px: 1.75, py: 1.1, borderRadius: 3, borderTopRightRadius: me ? 4 : undefined, borderTopLeftRadius: me ? undefined : 4, bgcolor: me ? "primary.main" : "action.hover", color: me ? "primary.contrastText" : "text.primary" }}>
        <Typography variant="body2" className={caret ? "caret" : undefined} sx={{ lineHeight: 1.55 }}>
          {text || "…"}
        </Typography>
      </Box>
    </Box>
  );
}

function Scorecard({ items, passScore }: { items: ScoreItem[]; passScore: number }) {
  const got = items.filter((i) => i.ok).reduce((n, i) => n + i.weight, 0);
  return (
    <Box component="section" aria-label="Scorecard" data-testid="scorecard">
      <Stack direction="row" alignItems="baseline" sx={{ mb: 1 }}>
        <Typography variant="subtitle2" sx={{ flex: 1 }}>
          Scorecard
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {got} now · {passScore} to pass
        </Typography>
      </Stack>
      <Stack component="ul" spacing={1} sx={{ m: 0, p: 0, listStyle: "none" }}>
        {items.map((i) => (
          <Stack component="li" key={i.id} direction="row" spacing={1} alignItems="flex-start" data-score={i.id} data-ok={i.ok ? "true" : "false"}>
            {i.ok ? <CheckCircleIcon fontSize="small" color="success" titleAccess="met" /> : <RadioButtonUncheckedIcon fontSize="small" color="disabled" titleAccess="not yet" />}
            <Box>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>
                {i.label}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {i.id === "listen" ? `You: ${i.value}% of words · target ${i.target}` : `${i.value} · target ${i.target}`}
              </Typography>
            </Box>
          </Stack>
        ))}
      </Stack>
    </Box>
  );
}

function Result({ r, onAgain, passScore }: { r: PracticeResult; onAgain: () => void; passScore: number }) {
  return (
    <Card sx={{ borderColor: r.passed ? "success.main" : "warning.main", borderWidth: 2 }} data-testid="result" aria-live="polite">
      <CardContent>
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 1 }}>
          <EmojiEventsIcon color={r.passed ? "success" : "warning"} />
          <Typography variant="h6" component="h2" sx={{ flex: 1 }}>
            {r.passed ? "Certified for this buyer" : "Not certified yet"}
          </Typography>
          <Chip color={r.passed ? "success" : "warning"} label={`${r.score} / 100`} data-testid="final-score" />
        </Stack>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
          {r.turns} turns, buyer ended at mood {r.mood} ({moodLabel(r.mood).toLowerCase()}). {passScore} and no pressure tactics passes.
        </Typography>
        <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
          {r.notes.length ? r.notes.map((n) => <li key={n}><Typography variant="body2">{n}</Typography></li>) : <li><Typography variant="body2">Every criterion met.</Typography></li>}
        </Box>
        <Button sx={{ mt: 1.5 }} variant="outlined" onClick={onAgain} data-testid="again">
          Start a new call
        </Button>
      </CardContent>
    </Card>
  );
}

export default function Practice() {
  const { pid } = useParams();
  const q = usePersonasQuery();
  useCacheHit(q);
  const dispatch = useAppDispatch();
  const live = useAppSelector((s) => s.practiceLive);
  const [finish, { isLoading: finishing }] = useFinishCallMutation();
  const [restart] = useRestartCallMutation();
  const [text, setText] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const items = q.data?.items ?? [];
  const p: Persona | undefined = items.find((x) => x.id === (pid ?? "cfo"));
  const streaming = live?.status === "streaming" && live.personaId === p?.id;
  const passScore = q.data?.pass_score ?? 75;
  const certified = items.filter((x) => x.result?.passed).length;

  useEffect(() => {
    log.current?.scrollTo?.({ top: log.current.scrollHeight });
  }, [p?.turns.length, live?.buyer]);
  useEffect(() => () => stopStream("turn"), []);

  const send = (t: string) => {
    const v = t.trim();
    if (!v || !p || streaming || p.result) return;
    setText("");
    dispatch(runTurn(p.id, v));
  };
  const end = async () => {
    if (!p) return;
    try {
      const r = await finish(p.id).unwrap();
      dispatch(ui.actions.announce(`Call scored: ${r.score} out of 100, ${r.passed ? "certified" : "not certified yet"}.`));
    } catch (e) {
      dispatch(ui.actions.toast({ severity: "warning", message: (e as { message?: string }).message ?? "Say something to the buyer before you end the call." }));
    }
  };

  return (
    <Stack spacing={2.5}>
      <Stack direction={{ xs: "column", sm: "row" }} alignItems={{ sm: "center" }} spacing={1}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h4" component="h1">
            Practice calls
          </Typography>
          <Typography variant="body2" color="text.secondary">
            A buyer persona answers in real time. Their mood moves with what you say.
          </Typography>
        </Box>
        <Chip icon={<EmojiEventsIcon />} color={certified === items.length && items.length ? "success" : "default"} variant="outlined" label={`${certified} of ${items.length || 3} buyers certified`} data-testid="cert-progress" />
      </Stack>

      <Grid container spacing={1.5} component="nav" aria-label="Buyers">
        {(items.length ? items : [null, null, null]).map((x, k) =>
          x ? (
            <Grid key={x.id} size={{ xs: 12, sm: 4 }}>
              <Card sx={{ borderColor: x.id === p?.id ? "primary.main" : undefined, borderWidth: x.id === p?.id ? 2 : 1 }}>
                <CardActionArea component={RouterLink} to={`/practice/${x.id}`} aria-current={x.id === p?.id ? "page" : undefined} data-persona={x.id}>
                  <CardContent sx={{ py: 1.25 }}>
                    <Stack direction="row" alignItems="center" spacing={1}>
                      <Typography variant="subtitle2" sx={{ flex: 1 }}>
                        {x.name}, {x.title}
                      </Typography>
                      {x.result && <Chip size="small" color={x.result.passed ? "success" : "warning"} label={x.result.score} />}
                    </Stack>
                    <Typography variant="caption" color="text.secondary">
                      {x.company} · {x.difficulty}
                    </Typography>
                  </CardContent>
                </CardActionArea>
              </Card>
            </Grid>
          ) : (
            <Grid key={k} size={{ xs: 12, sm: 4 }}>
              <Skeleton variant="rounded" height={64} />
            </Grid>
          ),
        )}
      </Grid>

      {q.isError && <Alert severity="error">Could not load the buyers. {(q.error as { message?: string })?.message}</Alert>}

      {p && (
        <Grid container spacing={2.5}>
          <Grid size={{ xs: 12, md: 8 }}>
            <Stack spacing={2}>
              {p.result && <Result r={p.result} passScore={passScore} onAgain={() => restart(p.id)} />}
              <Card component="section" aria-label={`Call with ${p.name}`}>
                <CardContent>
                  <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
                    <strong>Your goal:</strong> {p.goal}
                  </Typography>
                  <Stack ref={log} role="log" aria-label="Conversation" aria-live="off" spacing={1.5} sx={{ height: { xs: 340, md: 400 }, overflowY: "auto", pr: 0.5, mb: 1.5 }} tabIndex={0} data-testid="chat">
                    <Bubble who="buyer" name={p.name} text={p.opener} />
                    {p.turns.map((t, i) => (
                      <Stack key={i} spacing={1.5} sx={{ display: "flex", flexDirection: "column" }}>
                        <Bubble who="seller" name="You" text={t.seller} />
                        <Bubble who="buyer" name={p.name} text={t.buyer} />
                      </Stack>
                    ))}
                    {live && live.personaId === p.id && (
                      <>
                        <Bubble who="seller" name="You" text={live.seller} />
                        {live.status === "streaming" && <Bubble who="buyer" name={p.name} text={live.buyer} caret />}
                      </>
                    )}
                  </Stack>
                  {live?.status === "error" && live.personaId === p.id && (
                    <Alert severity="error" sx={{ mb: 1 }}>
                      {live.error}
                    </Alert>
                  )}
                  {!p.result && (
                    <>
                      <Stack direction="row" spacing={0.75} sx={{ mb: 1.25, flexWrap: "wrap", rowGap: 0.75 }} role="group" aria-label="Suggested lines">
                        {p.suggestions.map((s, i) => (
                          <Chip key={i} size="small" variant="outlined" clickable label={s.length > 54 ? s.slice(0, 52) + "…" : s} title={s} onClick={() => setText(s)} data-suggest={i} disabled={streaming} />
                        ))}
                      </Stack>
                      <Stack direction="row" spacing={1} alignItems="flex-end">
                        <TextField
                          fullWidth
                          multiline
                          maxRows={4}
                          size="small"
                          label={`Say something to ${p.name.split(" ")[0]}`}
                          value={text}
                          onChange={(e) => setText(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" && !e.shiftKey) {
                              e.preventDefault();
                              send(text);
                            }
                          }}
                          disabled={streaming}
                          inputProps={{ "data-testid": "say", maxLength: 1200 }}
                          helperText="Enter sends, Shift+Enter adds a line"
                        />
                        {streaming ? (
                          <IconButton color="inherit" aria-label="Stop the reply" onClick={() => stopStream("turn")} data-testid="stop-reply">
                            <StopIcon />
                          </IconButton>
                        ) : (
                          <Button variant="contained" endIcon={<SendIcon />} onClick={() => send(text)} disabled={!text.trim()} data-testid="send" sx={{ mb: 3 }}>
                            Send
                          </Button>
                        )}
                      </Stack>
                    </>
                  )}
                </CardContent>
              </Card>
            </Stack>
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <Card sx={{ position: { md: "sticky" }, top: { md: 72 } }}>
              <CardContent>
                <Stack direction="row" alignItems="baseline" sx={{ mb: 0.5 }}>
                  <Typography variant="subtitle2" sx={{ flex: 1 }}>
                    Buyer mood
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 700 }} data-testid="mood-label">
                    {moodLabel(p.mood)} · {p.mood}
                  </Typography>
                </Stack>
                <LinearProgress variant="determinate" value={p.mood} color={p.mood < 35 ? "error" : p.mood < 60 ? "warning" : "success"} aria-label="Buyer mood" sx={{ height: 8, borderRadius: 4, mb: 2 }} />
                <Scorecard items={p.scorecard} passScore={passScore} />
                {!p.result && (
                  <Button fullWidth variant="contained" color="secondary" sx={{ mt: 2 }} onClick={end} disabled={finishing || streaming || p.turns.length === 0} data-testid="end-call">
                    End call and score
                  </Button>
                )}
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}
    </Stack>
  );
}
