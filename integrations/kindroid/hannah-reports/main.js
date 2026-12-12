const { execFileSync } = require("node:child_process");
const { createHmac, timingSafeEqual } = require("node:crypto");
const { readFileSync } = require("node:fs");

function kin(args, input) {
  return execFileSync("kin", args, {
    input, encoding: "utf8", stdio: ["pipe", "pipe", "ignore"], timeout: 5000,
  });
}

function check(condition) {
  if (!condition) throw new Error();
}

function receive(file) {
  const receiver = JSON.parse(kin(["files", "get", "receiver.json"]));
  check(/^[0-9a-f]{64}$/.test(receiver.secret) && Number.isSafeInteger(receiver.version));
  const delivery = JSON.parse(kin(["files", "get", file]));
  const body = delivery.body ?? Buffer.from(delivery.body_base64, "base64").toString("utf8");
  const { payload, mac } = typeof body === "string" ? JSON.parse(body) : body;
  check(typeof payload === "string" && payload.length <= 16000 && /^[0-9a-f]{64}$/.test(mac));
  const expected = createHmac("sha256", receiver.secret).update(payload).digest();
  check(timingSafeEqual(expected, Buffer.from(mac, "hex")));
  const { version, sent, kin: target, reports } = JSON.parse(payload);
  const now = Math.floor(Date.now() / 1000);
  check(target === receiver.kin && /^[a-zA-Z0-9_-]{1,128}$/.test(target));
  check(Number.isSafeInteger(version) && version > receiver.version);
  check(Number.isSafeInteger(sent) && Math.abs(now - sent) <= 120);
  check(Array.isArray(reports) && reports.length > 0 && reports.length <= 6);
  const seen = new Set();
  for (const { key, text, until } of reports) {
    check(/^harness_report_0[1-6]$/.test(key) && !seen.has(key));
    seen.add(key);
    check(typeof text === "string" && text.length <= 1000 && !text.includes("\0"));
    check(Number.isSafeInteger(until) && (text ? until > now && until <= sent + 86400 : until === 0));
  }
  // One run at a time. Claim before telling, including across interrupted runs.
  kin(["files", "put", "receiver.json"], JSON.stringify({ ...receiver, version }));
  for (const { key, text, until } of reports) {
    const seconds = until - Math.ceil(Date.now() / 1000);
    const args = ["tell", "--kin", target, "--key", key];
    if (text && seconds > 0) args.splice(1, 0, text);
    kin([...args, "--ttl", String(Math.max(0, seconds) / 3600)]);
  }
  return version;
}

try {
  const event = JSON.parse(readFileSync(0, "utf8"));
  check(event.trigger === "inbound" && event.id === "reports" && /^inbox\/[a-zA-Z0-9_.-]+\.json$/.test(event.file));
  let accepted;
  try {
    accepted = receive(event.file);
  } finally {
    kin(["files", "rm", event.file]);
  }
  kin(["return", JSON.stringify({ accepted })]);
} catch {
  kin(["end", "--failed", "Report delivery unconfirmed. Check the harness."]);
}
