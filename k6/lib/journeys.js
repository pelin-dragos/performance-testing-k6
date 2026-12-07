// What a visitor does. The mix between these journeys is set by the scripts that use them.
import { signedIn } from "./auth.js";
import { get, post } from "./client.js";
import { pick, SORTS, think } from "./data.js";

function lookAtProduct(catalogue) {
  const id = pick(catalogue.productIds);
  get(`/products/${id}`, "/products/{id}", (b) => b.id === id);
  get(`/products/${id}/related`, "/products/{id}/related", Array.isArray);
  return id;
}

export function browse(catalogue) {
  get("/categories/tree", "/categories/tree", (b) => b.length > 0);
  const page = 1 + Math.floor(Math.random() * catalogue.pages);
  get(`/products?page=${page}&sort=${pick(SORTS)}`, "/products", (b) => !!b.data);
  think();

  // Filtering can legitimately return nothing, so only the shape is checked.
  const filter = pick([
    `by_brand=${pick(catalogue.brandIds)}`,
    `by_category_slug=${encodeURIComponent(pick(catalogue.categorySlugs))}`,
  ]);
  get(`/products?${filter}`, "/products?filter", (b) => Array.isArray(b.data));
  think();

  const term = encodeURIComponent(pick(catalogue.terms));
  get(`/products/search?q=${term}`, "/products/search", (b) => b.data.length > 0);
  think();

  lookAtProduct(catalogue);
}

export function fillCart(catalogue) {
  const cart = post("/carts", "/carts", {}, 201, (b) => !!b.id);
  const items = 1 + Math.floor(Math.random() * 3);
  for (let i = 0; i < items; i += 1) {
    const id = lookAtProduct(catalogue);
    think();
    post(`/carts/${cart.id}`, "/carts/{id}", { product_id: id, quantity: 1 }, 200, (b) => !!b.result);
  }
  get(`/carts/${cart.id}`, "/carts/{id}", (b) => b.cart_items.length > 0);
  return cart.id;
}

function orderBody(cartId) {
  return {
    cart_id: cartId,
    payment_method: "cash-on-delivery",
    payment_details: {},
    billing_street: "Test Street 1",
    billing_city: "Testville",
    billing_country: "Testland",
  };
}

export function guestOrder(catalogue) {
  const cartId = fillCart(catalogue);
  think();
  const body = {
    ...orderBody(cartId),
    guest_email: `guest.${__VU}.${__ITER}@example.test`,
    guest_first_name: "Perf",
    guest_last_name: "Guest",
  };
  post("/invoices/guest", "/invoices/guest", body, 201, (b) => !!b.id);
}

export function signedInOrder(catalogue) {
  const token = signedIn();
  const cartId = fillCart(catalogue);
  think();
  post("/invoices", "/invoices", orderBody(cartId), 201, (b) => !!b.id, token);
  get("/invoices", "/invoices", (b) => b.data.length > 0, token);
}
