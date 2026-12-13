const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const fixture = JSON.parse(fs.readFileSync(0, "utf8"));
const source = fs.readFileSync(path.resolve(__dirname, "../integrations/kindroid/hannah-reports/main.js"), "utf8");
let receiver = fixture.receiver;
const file = "inbox/example.json";

function deliver(body) {
  const calls = [];
  const modules = {
    "node:fs": { readFileSync: () => JSON.stringify({trigger:"inbound", id:"reports", file}) },
    "node:child_process": {
      execFileSync(cmd, args, options) {
        assert.equal(cmd, "kin");
        calls.push(Array.from(args));
        if (args[0] === "files" && args[1] === "get") {
          return JSON.stringify(args[2] === file ? {body} : receiver);
        }
        if (args[1] === "put") receiver = JSON.parse(options.input);
        return "";
      },
    },
  };
  vm.runInNewContext(source, { require: name => modules[name] ?? require(name), Buffer });
  assert.ok(calls.some(args => args[1] === "rm" && args[2] === file));
  return calls;
}

const envelope = JSON.parse(fixture.body);
const forged = deliver(JSON.stringify({...envelope, payload: envelope.payload + " "}));
assert.ok(!forged.some(args => args[0] === "tell"));
const delivered = deliver(fixture.body);
const tells = delivered.filter(args => args[0] === "tell");
assert.equal(tells.length, fixture.expected);
assert.ok(tells[0].includes("fixture"));
assert.ok(tells[0].includes("harness_report_01"));
if (fixture.expected === 1) assert.match(tells[0][1], /Fixture saved/);
else for (const tell of tells) assert.ok(tell[1].includes("日".repeat(890)));
assert.ok(!tells[0].includes("--reach-out"));
assert.equal(delivered.at(-1)[0], "return");
assert.ok(!deliver(fixture.body).some(args => args[0] === "tell"));
process.stdout.write(delivered.at(-1)[1]);
