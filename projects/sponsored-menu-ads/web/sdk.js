// Client SDK for the sponsored placement API, for use on a retailer's online menu.
export function sponsoredClient({ base = "", shopperId }) {
  async function post(path, body) {
    const res = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }
  return {
    decide: (category = "", slots = 2) => post("/v1/decisions", { shopper_id: shopperId, category, slots }),
    impression: (token) => post("/v1/events", { token, type: "impression" }),
    click: (token) => post("/v1/events", { token, type: "click" }),
    purchase: (orderId, productId) => post("/v1/purchases", { order_id: orderId, shopper_id: shopperId, product_id: productId }),
  };
}
