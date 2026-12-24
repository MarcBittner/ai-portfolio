// The standalone server serves no static files unless they are placed next to it.
import { cpSync } from 'node:fs';

cpSync('.next/static', '.next/standalone/apps/web/.next/static', { recursive: true });
