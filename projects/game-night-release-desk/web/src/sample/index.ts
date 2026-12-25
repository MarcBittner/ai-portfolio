import type { Input } from "../plan";
import apps from "./apps.csv?raw";
import current from "./current.graphql?raw";
import features from "./features.csv?raw";
import operations from "./operations.graphql?raw";
import proposed from "./proposed.graphql?raw";
import screens from "./screens.csv?raw";

export const SAMPLE: Input = {
  current, proposed, operations, apps, screens, features, hours: 24, audience: 1, limit: 200, forced: [], choices: {},
};
