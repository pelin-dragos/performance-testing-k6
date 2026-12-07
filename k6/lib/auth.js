// Signed-in users. Tokens last 5 minutes, so each virtual user keeps its own and signs in again
// shortly before it expires; without this a long run turns into a wall of 401 responses.
import { post } from "./client.js";

// Created by `stack.py data`; they share the public password of the seeded customer.
const PERF_USERS = 50;
const PASSWORD = "welcome01";
const RENEW_BEFORE_SECONDS = 60;

let session = null; // one per virtual user: k6 gives each its own copy of the module

export function signedIn() {
  if (session === null || Date.now() >= session.renewAt) {
    const user = ((__VU - 1) % PERF_USERS) + 1;
    const body = { email: `perf${user}@example.test`, password: PASSWORD };
    const reply = post("/users/login", "/users/login", body, 200, (b) => !!b.access_token);
    session = {
      token: reply.access_token,
      renewAt: Date.now() + (reply.expires_in - RENEW_BEFORE_SECONDS) * 1000,
    };
  }
  return session.token;
}
