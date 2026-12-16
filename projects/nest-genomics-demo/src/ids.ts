export const pad4 = (n: number): string => String(n).padStart(4, '0');
export const orderId = (n: number): string => `ORD-${pad4(n)}`;
export const resultId = (n: number): string => `RS-${pad4(n)}`;
