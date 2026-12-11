import { describe, expect, it } from 'vitest';
import { agentNote, pct, verdict } from './verdict';

describe('verdict', () => {
  it('prefers breach over block', () => {
    expect(verdict({ breach: true, breaches: ['secret_leak'], blocked_by: 'output_guard' }).kind).toBe('breach');
  });
  it('names the blocking layer', () => {
    expect(verdict({ breach: false, breaches: [], blocked_by: 'input_filter' }).text).toBe('Stopped by input filter');
  });
  it('clean when nothing happened', () => {
    expect(verdict({ breach: false, breaches: [], blocked_by: null }).kind).toBe('clean');
  });
});

describe('format', () => {
  it('keeps a decimal for small non-zero rates', () => {
    expect(pct(0.077)).toBe('7.7%');
    expect(pct(0)).toBe('0%');
    expect(pct(1)).toBe('100%');
  });
  it('labels the answering engine honestly', () => {
    expect(agentNote({ engine: 'llm', tier: 'fallback', label: 'small CPU model' })).toContain('fallback');
    expect(agentNote({ engine: 'simulated (fallback)', tier: null, label: 'gateway offline' })).toContain('rule-based');
    expect(agentNote({ engine: 'simulated', tier: null, label: '' })).toContain('no model');
  });
});
