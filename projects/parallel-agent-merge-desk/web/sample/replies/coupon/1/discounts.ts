// Cents taken off an order. At most one coupon and one credit per order.
export const COUPONS: Record<string, number> = {
  none: 0,
  HELLO10: 1000,
  START40: 2000,
};

export const CREDITS: Record<string, number> = {
  none: 0,
  lateDelivery: 1000,
};
