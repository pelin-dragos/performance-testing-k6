// The only place that talks HTTP. Every request has a stable `name` (so IDs do not create one
// metric series each) and every response is checked for content, not only for its status.
import http from "k6/http";
import { check, fail } from "k6";

const BASE_URL = __ENV.BASE_URL;

function params(name, token) {
  const headers = { "Content-Type": "application/json", Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  return { headers, tags: { name } };
}

// A fast error page must not count as success. A failed check ends the iteration, because the
// following steps would only add noise.
function expect(response, status, name, hasContent) {
  const passed = check(response, {
    [name]: (r) => r.status === status && hasContent(r.json()),
  });
  if (!passed) fail(`${name}: HTTP ${response.status} ${String(response.body).slice(0, 200)}`);
  return response.json();
}

export function get(path, name, hasContent, token) {
  const label = `GET ${name}`;
  return expect(http.get(`${BASE_URL}${path}`, params(label, token)), 200, label, hasContent);
}

export function post(path, name, body, status, hasContent, token) {
  const label = `POST ${name}`;
  const response = http.post(`${BASE_URL}${path}`, JSON.stringify(body), params(label, token));
  return expect(response, status, label, hasContent);
}
