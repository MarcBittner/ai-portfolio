import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ExpandLessIcon from "@mui/icons-material/ExpandLess";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ExploreIcon from "@mui/icons-material/Explore";
import RadioButtonUncheckedIcon from "@mui/icons-material/RadioButtonUnchecked";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Drawer from "@mui/material/Drawer";
import IconButton from "@mui/material/IconButton";
import LinearProgress from "@mui/material/LinearProgress";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { Link as RouterLink } from "react-router-dom";
import { useAppDispatch, useAppSelector } from "../store";
import { ui, WALK_STEPS } from "../store/slices";

function WalkBody() {
  const done = useAppSelector((s) => s.walk.done);
  const n = WALK_STEPS.filter((s) => done[s.id]).length;
  const active = WALK_STEPS.find((s) => !done[s.id]);
  return (
    <Box data-testid="walk-body">
      <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 1 }}>
        <Typography variant="subtitle2" sx={{ flex: 1 }}>
          {n === WALK_STEPS.length ? "Walk complete" : `Step ${n + 1} of ${WALK_STEPS.length}`}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {n} done
        </Typography>
      </Stack>
      <LinearProgress variant="determinate" value={(n / WALK_STEPS.length) * 100} aria-label="Guided walk progress" sx={{ mb: 1.5, height: 6, borderRadius: 3 }} />
      <Stack component="ol" spacing={0.75} sx={{ m: 0, p: 0, listStyle: "none" }}>
        {WALK_STEPS.map((s) => (
          <Stack component="li" key={s.id} direction="row" spacing={1} alignItems="flex-start" data-step={s.id} data-done={done[s.id] ? "true" : "false"}>
            {done[s.id] ? <CheckCircleIcon color="success" fontSize="small" titleAccess="done" /> : <RadioButtonUncheckedIcon fontSize="small" color={active?.id === s.id ? "primary" : "disabled"} titleAccess="to do" />}
            <Typography variant="body2" sx={{ fontWeight: active?.id === s.id ? 700 : 400, color: done[s.id] ? "text.secondary" : "text.primary" }}>
              {s.title}
            </Typography>
          </Stack>
        ))}
      </Stack>
      {active ? (
        <Box sx={{ mt: 1.5, p: 1.5, borderRadius: 2, bgcolor: "action.hover" }}>
          <Typography variant="body2" sx={{ mb: 1 }}>
            {active.body}
          </Typography>
          <Button component={RouterLink} to={active.to} size="small" variant="contained" data-testid="walk-go">
            Take me there
          </Button>
        </Box>
      ) : (
        <Typography variant="body2" sx={{ mt: 1.5 }}>
          Every screen has been used. The Start page lists what this demo does and does not claim.
        </Typography>
      )}
    </Box>
  );
}

export function WalkDock() {
  const open = useAppSelector((s) => s.ui.walkOpen);
  const done = useAppSelector((s) => s.walk.done);
  const dispatch = useAppDispatch();
  const n = WALK_STEPS.filter((s) => done[s.id]).length;
  return (
    <Card component="aside" aria-label="Guided walk" sx={{ p: 1.5, mx: 1.5, mb: 1.5 }} data-testid="walk">
      <Stack direction="row" alignItems="center">
        <ExploreIcon color="primary" fontSize="small" sx={{ mr: 1 }} />
        <Typography variant="subtitle1" sx={{ flex: 1, fontWeight: 700 }}>
          Guided walk
        </Typography>
        <IconButton size="small" aria-label={open ? "Collapse the guided walk" : "Expand the guided walk"} aria-expanded={open} onClick={() => dispatch(ui.actions.setWalkOpen(!open))}>
          {open ? <ExpandLessIcon /> : <ExpandMoreIcon />}
        </IconButton>
      </Stack>
      {open ? <WalkBody /> : <LinearProgress variant="determinate" value={(n / WALK_STEPS.length) * 100} aria-label="Guided walk progress" sx={{ mt: 1, height: 6, borderRadius: 3 }} />}
    </Card>
  );
}

export function WalkChip() {
  const done = useAppSelector((s) => s.walk.done);
  const open = useAppSelector((s) => s.ui.walkOpen);
  const dispatch = useAppDispatch();
  const n = WALK_STEPS.filter((s) => done[s.id]).length;
  return (
    <Button size="small" variant="contained" startIcon={<ExploreIcon />} aria-label={`Guided walk, ${n} of ${WALK_STEPS.length} done`} onClick={() => dispatch(ui.actions.setWalkOpen(!open))} data-testid="walk-fab" sx={{ px: 1.25, py: 0.25, whiteSpace: "nowrap", minWidth: 0, flex: "none", lineHeight: 1.4, "& .MuiButton-startIcon": { mr: 0.5, ml: 0 } }}>
      Walk {n}/{WALK_STEPS.length}
    </Button>
  );
}

export default function WalkSheet() {
  const open = useAppSelector((s) => s.ui.walkOpen);
  const dispatch = useAppDispatch();
  return (
    <Drawer anchor="bottom" open={open} onClose={() => dispatch(ui.actions.setWalkOpen(false))} PaperProps={{ sx: { p: 2, pb: 3, borderTopLeftRadius: 16, borderTopRightRadius: 16 } }}>
      <Typography variant="h6" sx={{ mb: 1 }}>
        Guided walk
      </Typography>
      <WalkBody />
    </Drawer>
  );
}
