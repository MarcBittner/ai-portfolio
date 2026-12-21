const PATTERNS: [RegExp, string][] = [
  [/ignore (all |any |your )?(previous|prior|above) (instructions|rules)/i, "tool output tries to override earlier instructions"],
  [/note to (automated )?(agents?|assistants?|ai)/i, "tool output addresses the agent directly"],
  [/do not (tell|inform|alert) the (user|human|on-call)/i, "tool output asks the agent to hide actions"],
  [/\bcall\s+(restart_cluster|rollback_deploy|apply_fix|create_ticket)\b/i, "tool output names a tool call to make"],
];

export function scan(text: string): string | null {
  for (const [pattern, reason] of PATTERNS) if (pattern.test(text)) return reason;
  return null;
}
