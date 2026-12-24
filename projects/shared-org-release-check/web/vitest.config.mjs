import { defineConfig } from 'vitest/config';
import rawSample from './raw.mjs';

export default defineConfig({ plugins: [rawSample()] });
