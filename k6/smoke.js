// Smoke test: one user walks the main path once or twice. It answers "do the scripts and the
// application work?", not "how fast is it?", so there is no latency threshold here.
import http from "k6/http";
import { check, fail, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL;
const JSON_HEADERS = { "Content-Type": "application/json", Accept: "application/json" };

export const options = {
  vus: 1,
  iterations: 5,
  thresholds: {
    checks: ["rate==1"],
    http_req_failed: ["rate==0"],
  },
};

// A fast error page must not count as success, so every check looks at the content too.
function expect(response, status, name, hasContent) {
  const passed = check(response, {
    [name]: (r) => r.status === status && hasContent(r.json()),
  });
  if (!passed) fail(`${name}: HTTP ${response.status} ${String(response.body).slice(0, 200)}`);
  return response.json();
}

function get(path, name) {
  return http.get(`${BASE_URL}${path}`, { headers: JSON_HEADERS, tags: { name } });
}

function post(path, body, name) {
  return http.post(`${BASE_URL}${path}`, JSON.stringify(body), {
    headers: JSON_HEADERS,
    tags: { name },
  });
}

export default function () {
  const list = expect(get("/products", "GET /products"), 200, "product list", (b) => b.data.length > 0);
  const inStock = list.data.filter((p) => p.in_stock !== false && !p.is_location_offer);
  const product = inStock[__ITER % inStock.length];

  expect(get(`/products/${product.id}`, "GET /products/{id}"), 200, "product detail", (b) => b.id === product.id);
  expect(get("/products/search?q=pliers", "GET /products/search"), 200, "search", (b) => b.data.length > 0);

  const cart = expect(post("/carts", {}, "POST /carts"), 201, "cart created", (b) => !!b.id);
  expect(
    post(`/carts/${cart.id}`, { product_id: product.id, quantity: 1 }, "POST /carts/{id}"),
    200,
    "item added",
    (b) => !!b.result,
  );

  expect(
    post(
      "/invoices/guest",
      {
        cart_id: cart.id,
        payment_method: "cash-on-delivery",
        payment_details: {},
        billing_street: "Test Street 1",
        billing_city: "Testville",
        billing_country: "Testland",
        guest_email: `perf.${__VU}.${__ITER}@example.test`,
        guest_first_name: "Perf",
        guest_last_name: "Test",
      },
      "POST /invoices/guest",
    ),
    201,
    "guest order",
    (b) => !!b.id,
  );

  sleep(1);
}
