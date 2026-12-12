// The harness owns execution. This program never asserts that an effect occurred.
const { readFileSync } = require("node:fs");
const { execFileSync } = require("node:child_process");
const { actions } = require("./kin.json");
const event = JSON.parse(readFileSync(0, "utf8"));
const ok = event.trigger === "action" && event.group == null && event.input?.group == null
  && actions.some(action => action.name === event.action);
execFileSync("kin", ok
  ? ["end", "Intent only. Voice Harness handles execution separately. Outcome unknown."]
  : ["end", "--failed", "Unknown action or group chat."], { stdio: "inherit" });
