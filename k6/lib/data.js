// What the journeys choose from. It is read from the running application, so it follows the data
// set (the seed, or the larger one from `stack.py data`).
import { sleep } from "k6";
import { get } from "./client.js";

const PRODUCT_PAGES = 12; // up to 108 products: enough variety without reading a large catalogue
export const SORTS = ["name,asc", "name,desc", "price,asc", "price,desc"];

export function pick(items) {
  return items[Math.floor(Math.random() * items.length)];
}

// Pause as a person reading a page would. THINK=0 turns it off (smoke).
export function think() {
  const scale = Number(__ENV.THINK ?? 1);
  if (scale > 0) sleep((0.5 + Math.random() * 1.5) * scale);
}

export function loadCatalogue() {
  const first = get("/products", "/products", (b) => b.data.length > 0);
  const products = [...first.data];
  const pages = Math.min(first.last_page, PRODUCT_PAGES);
  for (let page = 2; page <= pages; page += 1) {
    products.push(...get(`/products?page=${page}`, "/products", (b) => b.data.length > 0).data);
  }

  // Location offers are priced differently and "Thor Hammer" may be added only once per cart.
  const buyable = products.filter(
    (p) => p.in_stock !== false && !p.is_location_offer && p.name !== "Thor Hammer",
  );
  const terms = [...new Set(buyable.map((p) => p.name.split(" ")[0].toLowerCase()))];

  return {
    productIds: buyable.map((p) => p.id),
    terms,
    pages,
    brandIds: get("/brands", "/brands", (b) => b.length > 0).map((b) => b.id),
    categorySlugs: get("/categories", "/categories", (b) => b.length > 0).map((c) => c.slug),
  };
}

// Asks once for everything the journeys can ask for with a bounded set of values, so a run
// can start from a warm cache. Combinations of filters are left to warm up by themselves.
export function warmCache(catalogue) {
  catalogue.productIds.forEach((id) => {
    get(`/products/${id}`, "/products/{id}", (b) => b.id === id);
    get(`/products/${id}/related`, "/products/{id}/related", Array.isArray);
  });
  catalogue.terms.forEach((term) => {
    get(`/products/search?q=${encodeURIComponent(term)}`, "/products/search", (b) => !!b.data);
  });
  get("/categories/tree", "/categories/tree", (b) => b.length > 0);
}
