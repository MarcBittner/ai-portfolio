import type { Bundle } from "../core/types.ts";
import candidate473 from "./candidate-4.7.3.yaml?raw";
import candidate480 from "./candidate-4.8.0.yaml?raw";
import destination473 from "./destination-4.7.3.yaml?raw";
import destination480 from "./destination-4.8.0.yaml?raw";
import migrations473 from "./migrations-4.7.3.sql?raw";
import migrations480 from "./migrations-4.8.0.sql?raw";
import queries472 from "./queries-4.7.2.sql?raw";
import queries480 from "./queries-4.8.0.sql?raw";
import running from "./running-4.7.2.yaml?raw";
import schema from "./schema.sql?raw";

export const SAMPLES: { id: string; label: string; bundle: Bundle }[] = [
  {
    id: "4.8.0",
    label: "4.8.0, a feature release",
    bundle: {
      running, schema, candidate: candidate480, destination: destination480,
      migrations: migrations480, runningQueries: queries472, candidateQueries: queries480,
    },
  },
  {
    id: "4.7.3",
    label: "4.7.3, a one-line patch",
    bundle: {
      running, schema, candidate: candidate473, destination: destination473,
      migrations: migrations473, runningQueries: queries472, candidateQueries: queries472,
    },
  },
];
