import type { House, SaleState } from './types.js';

export const newSale = (h: House): SaleState => ({
  plannedEnd: h.plannedEnd,
  opening: h.opening,
  step: h.step,
  end: h.plannedEnd,
  highest: null,
  leader: null,
  leadBid: null,
  history: [],
});
