# CCC third-party inventory

Read the [license map](LICENSE) before reuse. This inventory distinguishes
files shipped with the source or wheel from independently obtained software.
Check the exact versions and notices again before preparing any distribution.

## Included material

- `src/voice_harness/workspace_web/vendor/` ships in the wheel. Dan Fessler's
  [Trellis](https://github.com/DanFessler/trellis) 0.3.0 includes local focus
  and layout changes in the bundled assets. Retain the attribution and
  `LICENSE.md`, `LICENSE-NONCOMMERCIAL.md` and `LICENSE-COMMERCIAL.md`.
  The non-commercial terms restrict use and source sharing. Confirm any
  commercial or enterprise rights directly with the author. The summary
  and commercial text count organization size differently.
- In the same directory, keep `lucide-bases.svg` with
  `lucide-bases.LICENSE.txt` (Lucide ISC and Feather attribution, Cole Bemis
  and Lucide contributors). Keep `maplibre-gl.js` and `maplibre-gl.css`
  with `maplibre-gl.LICENSE.txt` (MapLibre contributors and included notices).
  Map styles, tiles and data have separate provider terms.
- `android/gradlew`, `gradlew.bat` and `gradle/wrapper/` under `android/`
  are Gradle wrapper material. Preserve the script headers and check the
  [Gradle license](https://github.com/gradle/gradle/blob/master/LICENSE)
  and component notices for the chosen distribution.
- Slide images `docs/harness/lauren-tan-slide-12m30s.jpg` and
  `docs/harness/lydia-hallie-sandbox-boundary.jpg` retain their respective
  rights. See the talk credits in the accompanying articles. Exclude
  `kindroid-api.md`, quoted provider examples and third-party excerpts
  from the original-work grants. Review permissions before republication.
- `fluid-speech-pro.json` records upstream attribution, hashes and a model
  license. It ships without weights. Generated lock data (`uv.lock`),
  generated integration manifests and built docs convey no additional
  rights to dependencies, upstream content or Zensical theme assets.
  Original template code retains its software license.

## Installed separately

| Source of versions | Components and boundary |
|---|---|
| `pyproject.toml`, `uv.lock` | NumPy, requests, sherpa-onnx, sounddevice, soundfile, pywebrtc-audio, PyYAML, regex, PyQt6 and optional PyQt6-WebEngine, supernotelib and Pillow. Check native libraries and transitive packages in each installation. |
| `requirements-phone.txt`, Android Gradle files | aiohttp and aiortc with media dependencies, Android SDK, Android Gradle plugin, OkHttp and WebRTC. Client packages require their own notice review. |
| `requirements-docs.txt`, workflows and scripts | Zensical, Markdown extensions, GitHub Actions, Python, uv, Node and development tools. Review published site assets separately. |
| Setup and worker scripts | Speech bundles, Fluid Speech Pro, parakeet.cpp, Pocket TTS, Silencio, JevOS, llama.cpp, Bonsai, OCR checkpoints and GPU runtimes have independent terms. Check each repository, model card and revision before use or redistribution. |
| External services | Kindroid, Codex, Hermes, Tailscale, cloud APIs and account access remain subject to their own terms. No provider data, access or rights come with CCC. |

## Unresolved frontend distribution

The tested PyQt6 and PyQt6-WebEngine packages declare GPL-3.0-only.
[Riverbank](https://www.riverbankcomputing.com/software/pyqt/intro) also
offers a commercial route. Qt has its own licensing and
[Qt WebEngine embeds Chromium](https://doc.qt.io/qt-6/qtwebengine-licensing.html)
with additional component obligations.

Review whether the Python desktop (`workspace_app.py`, `workspace_window.py`
and other Qt clients), embedded `workspace_web/index.html`, and Trellis
form one distributed work. `workspace.js`, `workspace_groups.js`,
`workspace_layout.js` and `workspace_map.js` import `vendor/trellis.js`
directly. The page loads `vendor/trellis.css`. The wheel contains these
assets even when the optional WebEngine runtime is installed separately.

Resolve whether GPL redistribution requirements can be met alongside
Trellis restrictions, or obtain appropriate permissions or separate or
replace components before shipping. Check Qt and Chromium source, notices
and replacement requirements for the actual build. Notices alone cannot
settle compatibility. The combined grant and package-wide license field
remain pending. No commercial rights or binary release are implied.
