---
title: CCC on Armada
description: Native Linux ARM64 setup and handheld acceptance for the Retroid Pocket 6.
kind: guide
scope: linux-arm64
status: current
reviewed: 2026-12-15
---

# CCC on Armada

The target is a native CCC host and Monitor in KDE on the
Retroid Pocket 6. The baseline is Armada 20261109.dfed5d6, Linux ARM64,
KDE Wayland, an 854 by 480 logical internal screen at 225 percent scale,
and PipeWire. The existing Ubuntu contract workflow pins Python 3.13.
The application lockfile includes ARM64 builds of Qt, Qt WebEngine,
sherpa-onnx, and the WebRTC audio library.

## Implementation and acceptance order

1. Set up locked Python dependencies under the Armada user. Use a separate
   local state directory and stock model fixtures for the first run.
2. Launch the local host and Monitor, send a synthetic text turn, and
   verify graceful stop, reconnect, and session persistence.
3. Fit Monitor to the handheld screen. Use a compact workspace, touch-sized
   controls, a panel picker, and saved per-app zoom. Test a conversation
   with the on-screen keyboard as well as a docked desktop layout.
4. Qualify Linux playback, then sustained capture through an available
   input device. The internal microphone remains unexposed on this Armada
   build. Confirm interruption, disconnect recovery, and a clean stop.
5. Qualify local CPU speech recognition and synthesis. Use native model
   files and executables or Python workers, with the existing recognition
   and synthesis contracts. Measure cold and warm starts and memory before
   enabling additional models on the handheld.
6. Verify optional Codex and phone services against their own local
   process and authentication contracts. Install a KDE application
   launcher and verify restart and suspend/resume on the device.

Use a separate local state root for the first launch. Recreate provider
credentials through the operator's usual setup on the Retroid. Preserve
the Windows session store and profiles as the source for any later migration.

## Install and launch

From a persistent CCC checkout on Armada, run these as the KDE
user. The installer uses `uv` on PATH or in the application's private bin
directory. It installs the locked Python 3.13 environment and the KDE launcher.

```sh
bash scripts/setup-armada.sh
bash scripts/setup-armada-speech.sh
```

Open **Voice Harness** from the KDE application launcher. **Panels** opens
views as tabs in a single area. **Keyboard** opens the built-in touch
keyboard. A touch on an editable text field also opens it. The zoom menu
saves the selected 100%, 125%, or 150% size for this layout. Use the launcher
action **Open desktop layout** when docked. It keeps its own workspace layout
and presentation settings. Both presentations use the same local host.
Tap **Stopped** in the toolbar to start the host, then use **Panels** to open
the profile and model settings for your provider.

The install defaults to `~/.local/share/voice-harness`. Its `state` directory
contains settings and sessions, and `assets` holds models. Keep models separate
from any Windows client state. For native speech, supply the existing Dictate
adapter, registry and ONNX model files in `assets/voice/dictate`. Install the
public Pocket TTS English config, weights, Alba profile and tokenizer in
`assets/pocket-tts/4.0.1`, using the same filenames as the Windows bundle.
The speech installer supplies the user-local audio library, matching sherpa-onnx
runtime library, CPU Pocket TTS Python runtime, and native Pocket TTS encoder.
Cloning also needs the licensed 18M cloning weights and its configuration.
[Speech asset layout](operations.md#windows-bundle)

The speaker and headset output follow the KDE default. Select a working USB
input in KDE before starting a local call. Treat playback monitors as output
only. Verify sustained physical capture, interruption, and resume with the
intended input in a disposable local-model conversation.

## Optional services

Install the native Codex CLI into PATH for the local Codex panel. Monitor
starts the authenticated local service on demand using the same state root.

For phone access, run `bash scripts/setup-armada.sh --phone`. The loopback
gateway is available with `~/.local/share/voice-harness/bin/start-monitor
--host --phone`. For a private HTTPS gateway, use `--phone-unix` together with
`--phone-origin` on that same command. Configure Tailscale Serve to proxy to
the socket at
`state/var/phone-serve/serve.sock` within the install directory. The trusted
proxy connects as root over that socket. Use Tailscale 1.104.4 or newer for
the Unix backend. [Tailscale advisory](https://tailscale.com/security-bulletins#ts-2026-016)

On the Retroid, Tailscale 1.106.4 starts at boot through the
`20-armada-upstream.conf` override for `tailscaled.service`. The user unit
`voice-harness-phone.service` starts the same local harness and its phone
gateway when KDE starts. Open the device's private Tailscale HTTPS name from
a phone or computer on the same Tailnet. For voice, the phone browser can
supply microphone input after the user grants access.

## Tailnet hardware telemetry

The Retroid and the Windows laptop can read each other's hardware telemetry
in **Nodes**. The Retroid also reads the Office PC and Hannah-Pi. These
connections use authenticated workers on TCP 18772, bound to each device's
Tailnet address. Each worker uses a dedicated empty model bundle, so its
status advertises no model offers. The phone appears through Tailnet presence
and can become a call endpoint when connected.

The Retroid runs `voice-harness-telemetry.service`. Hannah-Pi runs
`voice-harness-retroid-telemetry.service`. The two Windows PCs use the
**Voice Harness Retroid telemetry** task. Worker keys and peer registrations
live in the machines' private local state. [Worker enrollment](operations.md#enroll-a-worker-on-the-tailnet)

## Upgrade an installed handheld

Check for an active call, pending send, model job or running session first.
Finish work and close Monitor. Record the installed source revision, launcher
and enabled user units. Keep the prior application files for rollback. Leave
the state, assets, worker registration, private proxy and service names in
place. The telemetry worker uses a separate empty bundle. Check its source
path as well as the desktop installation before changing either one.

Stop the existing phone and telemetry user services while replacing the
application. Use the Armada checkout with the handheld launcher and the
same optional services as the prior install. Restart only the services that
were running. Confirm the private browser page loads, reload open clients
and use [Hannah 1.3.0 or later](operations.md#use-kindroid-hannah-on-android)
for new calls and typed messages. Confirm the enrolled peers reappear and
the telemetry worker still offers no models. If startup fails, restore the
previous application and launcher together. Preserve unresolved receipts.

## Retroid verification

The following observations describe the earlier Armada installation from
December 2026. Repeat the checks on the handheld before accepting the CCC
upgrade. Use synthetic data for phone sessions and test provider delivery
separately with explicit approval.

On Armada 20261109.dfed5d6, Monitor ran in KDE Wayland at 100%, 125%, and
150%. The maximized app had 853 by 406 logical pixels at 100%. The panel
picker opened a second tab, the on-screen keyboard inserted a test character,
and the zoom preference saved independently of the desktop layout. A local
fixture proved that a typed conversation survives a headless host restart.

The CPU Pocket TTS 18M model generated 24 kHz test speech and the local
sherpa-onnx recognizer returned the exact test phrase. PortAudio opened and
drained KDE's default output. Native Codex 0.172.0 responded through the
authenticated loopback service. The phone gateway passed its native local
tests for authentication, push-to-talk, and WebRTC microphone and reply
streams using synthetic audio. Its root-only Unix proxy also rejected a real
unprivileged socket connection. The WebRTC gateway uses DTLS 1.2 with
aiortc 1.17 on OpenSSL 4.1.
[OpenSSL 4.1 release notes](https://github.com/openssl/openssl/releases/tag/openssl-4.1.0)

From the Windows Tailnet peer, the Retroid's HTTPS page loaded with a valid
certificate, authenticated HTTPS and WebSocket requests listed sessions,
and a session request without the required origin was denied. Tailscale Serve
reports private access and proxies to the application's mode-0600 Unix socket.

The internal microphone still has no PipeWire capture source. Physical
touch, external microphone capture, device suspend/resume, signed-in provider
sessions, voice cloning, and live phone audio over Tailscale remain unverified.

[Platform decision](adr/083-native-armada-host.md) |
[Workflow verification](operations.md#verification)
