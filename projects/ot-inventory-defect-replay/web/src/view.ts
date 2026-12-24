export function outcome(failed: number, firstStep: number | null): string {
  return failed === 0 ? "All checks pass on this capture" : `Reproduced: state first goes wrong at delivery ${firstStep}`;
}
