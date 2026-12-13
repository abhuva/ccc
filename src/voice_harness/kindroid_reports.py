"""Opt-in, outbound-only delivery of temporary observations to the Hannah inbox."""

import argparse
from contextlib import closing
from hashlib import sha256
import hmac
from http.client import HTTPException, HTTPSConnection
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from urllib.parse import urlsplit

from .context_reports import ContextStore, MANUAL, SLOT_KEYS


def send(path, secret, batch):
    data = json.dumps(batch, separators=(",", ":"), ensure_ascii=False).encode()
    envelope = json.dumps({"payload": data.decode(), "mac": hmac.digest(secret.encode(), data, "sha256").hex()})
    with closing(HTTPSConnection("in.kinusercontent.com", timeout=35)) as connection:
        connection.request("POST", path, envelope, {"Content-Type": "application/json"})
        result = connection.getresponse()
        if result.status != 200 or json.loads(result.read(1025)) != {"accepted": batch["version"]}:
            raise ValueError("Missing webhook acknowledgment.")


def _configuration(directory):
    config = json.loads((directory / "hannah-reports.json").read_text("utf-8-sig"))
    receiver = json.loads((directory / "receiver.json").read_text("utf-8-sig"))
    url = urlsplit(config["webhook"])
    secret, kin = receiver["secret"], receiver["kin"]
    sources = config["sources"]
    if (config["enabled"] is not True or url.scheme != "https" or url.netloc != "in.kinusercontent.com"
            or not url.path.startswith("/") or len(url.path) < 2 or url.fragment
            or not re.fullmatch(r"[a-f0-9]{64}", secret) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", kin)
            or not isinstance(sources, list) or not all(isinstance(s, str) for s in sources)):
        raise ValueError
    audience = "kindroid:" + sha256(kin.encode()).hexdigest()
    destination = sha256((audience + config["webhook"]).encode()).hexdigest()
    return destination, audience, set(sources) | {MANUAL}, url, kin, secret


def report_scope(directory):
    """Only non-credential fields may cross the operator boundary."""
    return _configuration(directory)[:3]


def publish(directory, *, resolve=None, expected=None):
    destination, audience, sources, url, kin, secret = _configuration(directory)
    if expected is not None and destination != expected:
        raise ValueError("Report destination changed.")
    store = ContextStore(directory)
    if resolve is not None:
        # After operator reconciliation, also clear any partially delivered slots on the next sync.
        store.finish(destination, resolve, {key: {"members": []} for key in SLOT_KEYS}, resolved=True)
        return 0
    now = int(time.time())
    claim = store.claim(destination, audience, set(sources), now)
    if not claim:
        return 0
    version, changes, slots = claim
    try:
        send(url.path + ("?" + url.query if url.query else ""), secret,
             {"version": version, "kin": kin, "sent": now, "reports": changes})
    except (HTTPException, OSError, ValueError, RecursionError):
        raise RuntimeError(f"Unconfirmed report {version}. Check the App before resolving.") from None
    store.finish(destination, version, slots)
    return len(changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path("var"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--initialize", action="store_true")
    group.add_argument("--resolve", type=int)
    group.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    try:
        if args.initialize:
            kin = input("Destination Kin ID: ").strip()
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", kin):
                raise ValueError
            args.state.mkdir(parents=True, exist_ok=True)
            with (args.state / "receiver.json").open("x", encoding="utf-8") as file:
                json.dump({"kin": kin, "secret": secrets.token_hex(32), "version": 0}, file)
            return
        while True:
            print("Checking approved observations…", flush=True)
            try:
                count = publish(args.state, resolve=args.resolve)
            except RuntimeError as error:
                if not args.watch:
                    raise
                # Another publisher may be in flight. A pending claim blocks
                # every send until acknowledged or explicitly reconciled.
                print(str(error), flush=True)
            else:
                print(f"Report slots updated: {count}", flush=True)
            if not args.watch:
                break
            time.sleep(300)
    except RuntimeError as error:
        parser.exit(1, str(error) + "\n")
    except (KeyError, TypeError, ValueError, AttributeError, OSError, sqlite3.Error):
        parser.exit(1, "Could not access reports. Check private configuration and saved delivery state.\n")


if __name__ == "__main__":
    main()
