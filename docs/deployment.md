---
title: Updates and rollback
kind: guide
scope: ccc
status: current
reviewed: 2026-12-15
---

# Update and roll back CCC

Check [Nodes](operations.md#nodes-and-activity) on the host. The version
comparison uses the running host as its reference and makes no Internet
request. Tailscale presence alone cannot reveal an installed APK version.
Check the phone's **App info** separately.

## Prepare

1. Choose a trusted revision. Check the release manifest at
   `src/voice_harness/release.json`. Python packaging, the Codex client,
   Monitor, workers and both Android builds use it. Raise the Android
   version code above every previously distributed build, including local
   builds. Change protocol numbers only for a coordinated wire change.
2. Keep a working copy of `scripts/deploy.py` outside the target checkout.
   Run it with Python 3.11 or later. Preview the intended change. Review
   dependency, service and storage changes separately.
3. Finish calls and jobs, save editors and stop the affected services on
   that machine. Check for pending sends and unconfirmed stops. Preserve
   their records. Leave other machines running while updating one node.

## Git installation

From the clean deployment checkout, fetch the agreed revision and review
the changes. The example uses PowerShell and a separate copy of the script.

```powershell
git fetch origin
$target = git rev-parse origin/main
git diff --stat HEAD $target
python ../deploy.py . --commit $target
python ../deploy.py . --commit $target --apply
```

Only a clean fast-forward to a full commit ID is accepted. Untracked files
outside ignored runtime locations also block the update. Keep local work
on its own branch or explicitly reconcile it before proceeding.

## Installed Linux package

For an existing source installation with the same dependencies, make a
ZIP containing just the tracked package. Use the reviewed commit on the
build machine. Transfer the ZIP and updater through the enrolled connection
and compare the SHA-256 with the value from that trusted build.

```sh
git -c core.autocrlf=false archive --format=zip -o ccc.zip HEAD src/voice_harness
sha256sum ccc.zip
python3 deploy.py "$installation" --archive ccc.zip --sha256 "$expected"
python3 deploy.py "$installation" --archive ccc.zip --sha256 "$expected" --apply
```

Set `installation` to the directory containing `src/voice_harness`. On the
Pi this is the worker directory. On [Armada](armada.md) it is the application
directory. Both services on each machine share that machine's package.
The updater replaces this directory of code only. Use the full setup
procedure if the runtime, launcher, native libraries or dependencies changed.

## Verify or recover

Restart only the previously enabled services. Check **Nodes** from an
enrolled peer for the expected release, protocol, capabilities and fresh
readings. A telemetry-only installation should have no model offers.
Check the private phone page and confirm that service identities and
saved settings survived. Use synthetic input for speech checks.

If a switch was interrupted, or the new build fails its checks, stop the
affected services. From the installation root run the saved updater.

```sh
python ../deploy.py . --rollback
python ../deploy.py . --rollback --apply
```

The receipt in `ccc-updates` inside the checkout's Git directory, or
`.ccc-updates` in a package installation, identifies the last switch.
Git rollback checks out the prior commit with detached HEAD and preserves
the branch at its newer revision. Switch back to the deployment branch
when ready to try the fix. Package rollback checks both copies for edits
and keeps the withdrawn package. Restart the services and repeat the checks.
Do not roll back state databases or retry uncertain effects. The updater
does not install APKs or publish Kindroid Apps.

## Acceptance on 15 December 2026

**Operator check.** Marc installed Hannah 1.3.0 and confirmed a phone call
worked with the updated Office gateway. This did not test a separate
Kindroid Tasks publication or physical Retroid microphone capture.

**Hardware and fixtures.** The Retroid passed the synthetic Linux host
restart, phone proxy, session, worker and offscreen handheld workspace
checks. It read telemetry from the Pi and both Windows machines.
The laptop reached the Pi and Retroid workers. The Office worker processed
synthetic silence. The Pi advertised no models. The private browser clients
on Office and the Retroid matched the deployed source. Repeat these checks
after a code switch. See [the decision](adr/084-release-and-rollback.md).
