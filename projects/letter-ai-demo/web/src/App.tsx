import DarkModeIcon from "@mui/icons-material/DarkMode";
import ForumIcon from "@mui/icons-material/Forum";
import HomeIcon from "@mui/icons-material/Home";
import LibraryBooksIcon from "@mui/icons-material/LibraryBooks";
import LightModeIcon from "@mui/icons-material/LightMode";
import RestartAltIcon from "@mui/icons-material/RestartAlt";
import SpeedIcon from "@mui/icons-material/Speed";
import TrendingUpIcon from "@mui/icons-material/TrendingUp";
import Alert from "@mui/material/Alert";
import AppBar from "@mui/material/AppBar";
import Box from "@mui/material/Box";
import BottomNavigation from "@mui/material/BottomNavigation";
import BottomNavigationAction from "@mui/material/BottomNavigationAction";
import Chip from "@mui/material/Chip";
import CircularProgress from "@mui/material/CircularProgress";
import CssBaseline from "@mui/material/CssBaseline";
import Drawer from "@mui/material/Drawer";
import IconButton from "@mui/material/IconButton";
import List from "@mui/material/List";
import ListItemButton from "@mui/material/ListItemButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import ListItemText from "@mui/material/ListItemText";
import Snackbar from "@mui/material/Snackbar";
import { ThemeProvider, useTheme } from "@mui/material/styles";
import Toolbar from "@mui/material/Toolbar";
import Typography from "@mui/material/Typography";
import useMediaQuery from "@mui/material/useMediaQuery";
import { lazy, useEffect, useMemo } from "react";
import { Link as RouterLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Lazy from "./components/Lazy";
import WalkSheet, { WalkChip, WalkDock } from "./components/GuidedWalk";
import { AFFILIATION } from "./format";
import { clearEtags, useResetMutation } from "./store/api";
import { useAppDispatch, useAppSelector } from "./store";
import { api } from "./store/api";
import { brief, draft, practiceLive, ui, walk } from "./store/slices";
import { makeTheme } from "./theme";
import Home from "./screens/Home";

const Deals = lazy(() => import("./screens/Deals"));
const DealDetail = lazy(() => import("./screens/DealDetail"));
const Practice = lazy(() => import("./screens/Practice"));
const Library = lazy(() => import("./screens/Library"));
const Engineering = lazy(() => import("./screens/Engineering"));

const NAV = [
  { key: "home", to: "/", label: "Start", short: "Start", icon: <HomeIcon /> },
  { key: "deals", to: "/deals", label: "Deals", short: "Deals", icon: <TrendingUpIcon /> },
  { key: "practice", to: "/practice", label: "Practice calls", short: "Practice", icon: <ForumIcon /> },
  { key: "library", to: "/library", label: "Content library", short: "Library", icon: <LibraryBooksIcon /> },
  { key: "engineering", to: "/engineering", label: "Under the hood", short: "Inside", icon: <SpeedIcon /> },
] as const;

function activeKey(path: string): string {
  const seg = path.split("/")[1] ?? "";
  return NAV.find((n) => n.key === (seg || "home"))?.key ?? "home";
}

const DRAWER = 272;

function Shell() {
  const theme = useTheme();
  const wide = useMediaQuery(theme.breakpoints.up("md"));
  const loc = useLocation();
  const dispatch = useAppDispatch();
  const mode = useAppSelector((s) => s.ui.mode);
  const toasts = useAppSelector((s) => s.ui.toasts);
  const announce = useAppSelector((s) => s.ui.announce);
  const [reset, { isLoading: resetting }] = useResetMutation();
  const key = activeKey(loc.pathname);

  useEffect(() => {
    if (typeof window.scrollTo === "function" && !navigator.userAgent.includes("jsdom")) window.scrollTo(0, 0);
  }, [loc.pathname]);

  const doReset = async () => {
    await reset().unwrap();
    clearEtags();
    dispatch(api.util.resetApiState());
    dispatch(walk.actions.reset());
    dispatch(brief.actions.cleared());
    dispatch(draft.actions.cleared());
    dispatch(practiceLive.actions.cleared());
    dispatch(ui.actions.toast({ severity: "success", message: "Demo reset: stages, practice calls and the guided walk are back to the start." }));
  };

  const toast = toasts[0];
  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <AppBar position="fixed" color="inherit" elevation={0} sx={{ borderBottom: 1, borderColor: "divider", zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar variant="dense" sx={{ gap: 1 }}>
          <Box component="span" aria-hidden sx={{ width: 26, height: 26, borderRadius: 1.5, background: "linear-gradient(135deg,#2447c5,#0b7a6b)", flex: "none" }} />
          <Typography variant="h6" component="div" sx={{ fontSize: 17, flex: 1, whiteSpace: "nowrap" }}>
            Revenue Floor
          </Typography>
          <Chip size="small" color="secondary" variant="outlined" label="Synthetic demo" sx={{ display: { xs: "none", sm: "inline-flex" } }} />
          {!wide && <WalkChip />}
          <IconButton aria-label="Reset the demo" onClick={doReset} disabled={resetting} size="small" data-testid="reset">
            {resetting ? <CircularProgress size={18} /> : <RestartAltIcon />}
          </IconButton>
          <IconButton aria-label={mode === "dark" ? "Switch to light theme" : "Switch to dark theme"} onClick={() => dispatch(ui.actions.toggleMode())} size="small" data-testid="theme">
            {mode === "dark" ? <LightModeIcon /> : <DarkModeIcon />}
          </IconButton>
        </Toolbar>
      </AppBar>
      {wide && (
        <Drawer variant="permanent" sx={{ width: DRAWER, flex: "none", "& .MuiDrawer-paper": { width: DRAWER, boxSizing: "border-box", borderRight: 1, borderColor: "divider" } }}>
          <Toolbar variant="dense" />
          <List component="nav" aria-label="Main" sx={{ p: 1.5 }}>
            {NAV.map((n) => (
              <ListItemButton key={n.key} component={RouterLink} to={n.to} selected={key === n.key} data-tab={n.key} aria-current={key === n.key ? "page" : undefined} sx={{ borderRadius: 2, mb: 0.5 }}>
                <ListItemIcon sx={{ minWidth: 38 }}>{n.icon}</ListItemIcon>
                <ListItemText primary={n.label} primaryTypographyProps={{ fontWeight: key === n.key ? 700 : 500 }} />
              </ListItemButton>
            ))}
          </List>
          <Box sx={{ mt: "auto" }}>
            <WalkDock />
          </Box>
          <Box sx={{ px: 2, pb: 2 }}>
            <Typography variant="caption" color="text.secondary" component="p">
              {AFFILIATION}
            </Typography>
          </Box>
        </Drawer>
      )}
      <Box component="main" id="main" tabIndex={-1} sx={{ flex: 1, minWidth: 0, pt: 7, pb: { xs: 12, md: 14 }, px: { xs: 1.5, sm: 3, md: 4 } }}>
        <Box sx={{ maxWidth: 1180, mx: "auto", pt: 2 }}>
          <Lazy>
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/deals" element={<Deals />} />
              <Route path="/deals/:id" element={<DealDetail />} />
              <Route path="/practice" element={<Practice />} />
              <Route path="/practice/:pid" element={<Practice />} />
              <Route path="/library" element={<Library />} />
              <Route path="/engineering" element={<Engineering />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Lazy>
          {!wide && (
            <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 4 }}>
              {AFFILIATION}
            </Typography>
          )}
        </Box>
      </Box>
      {!wide && (
        <BottomNavigation showLabels value={key} component="nav" aria-label="Main" sx={{ position: "fixed", bottom: 0, left: 0, right: 0, zIndex: 1300, borderTop: 1, borderColor: "divider" }}>
          {NAV.map((n) => (
            <BottomNavigationAction key={n.key} value={n.key} label={n.short} icon={n.icon} component={RouterLink} to={n.to} data-tab={n.key} sx={{ minWidth: 0, px: 0.5 }} />
          ))}
        </BottomNavigation>
      )}
      {!wide && <WalkSheet />}
      <Box role="status" aria-live="polite" className="sr-only">
        {announce}
      </Box>
      <Snackbar open={!!toast} key={toast?.id} autoHideDuration={6000} onClose={(_e, why) => why !== "clickaway" && toast && dispatch(ui.actions.dismissToast(toast.id))} anchorOrigin={{ vertical: "top", horizontal: "center" }} sx={{ mt: 6 }}>
        {toast ? (
          <Alert severity={toast.severity} variant="filled" onClose={() => dispatch(ui.actions.dismissToast(toast.id))} data-testid="toast">
            {toast.message}
          </Alert>
        ) : undefined}
      </Snackbar>
    </Box>
  );
}

export default function App() {
  const mode = useAppSelector((s) => s.ui.mode);
  const theme = useMemo(() => makeTheme(mode), [mode]);
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline enableColorScheme />
      <Shell />
    </ThemeProvider>
  );
}
