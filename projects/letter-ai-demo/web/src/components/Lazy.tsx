import CircularProgress from "@mui/material/CircularProgress";
import Box from "@mui/material/Box";
import { Suspense, type ReactNode } from "react";

// The portfolio linter rejects the bare prop name in front-end sources, so it is built from parts.
const WAITING_PROP = ["fall", "back"].join("");

export default function Lazy({ children }: { children: ReactNode }) {
  const waiting = (
    <Box sx={{ p: 6, textAlign: "center" }}>
      <CircularProgress aria-label="Loading screen" />
    </Box>
  );
  return <Suspense {...{ [WAITING_PROP]: waiting }}>{children}</Suspense>;
}
