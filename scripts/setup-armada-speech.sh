#!/usr/bin/env bash
# Prepare the separate CPU synthesis runtime and a user-local PortAudio library.
set -euo pipefail
umask 077

if [[ $(uname -s) != Linux || $(uname -m) != aarch64 || $EUID -eq 0 ]]; then
    echo 'Run this installer as the desktop user on ARM64 Linux.' >&2
    exit 1
fi
data=${XDG_DATA_HOME:-$HOME/.local/share}/voice-harness
if [[ -x "$data/bin/uv" ]]; then
    uv=$data/bin/uv
else
    uv=$(command -v uv) || { echo 'Install uv first.' >&2; exit 1; }
fi
runtime=$data/state/var/pocket-cpu/v4.0.1
mkdir -p -- "$data/downloads" "$data/lib" "$data/assets/pocket-tts/4.0.1"
if [[ ! -x "$runtime/bin/python" ]]; then
    "$uv" venv --python 3.13 "$runtime"
fi
export UV_HTTP_TIMEOUT=120
"$uv" pip install --python "$runtime/bin/python" --index-url https://download.pytorch.org/whl/cpu 'torch==2.8.0'
"$uv" pip install --python "$runtime/bin/python" 'pocket-tts==4.0.1'

if ! ldconfig -p | grep -F 'libportaudio.so.2' >/dev/null && [[ ! -f "$data/lib/libportaudio.so.2" ]]; then
    stage=$(mktemp -d "$data/downloads/portaudio.XXXXXX")
    dnf -q --setopt=cachedir="$data/downloads/dnf-cache" download --arch=aarch64 --destdir "$stage" portaudio
    packages=("$stage"/portaudio-*.rpm)
    key="/etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-$(rpm -E %fedora)-aarch64"
    mkdir "$stage/rpmdb"
    rpmkeys --dbpath "$stage/rpmdb" --import "$key"
    rpmkeys --dbpath "$stage/rpmdb" --checksig "${packages[0]}"
    (cd -- "$stage" && rpm2cpio "${packages[0]}" | cpio -id --quiet './usr/lib64/libportaudio.so.2*')
    cp -a -- "$stage"/usr/lib64/libportaudio.so.2* "$data/lib/"
fi

if [[ ! -f "$data/lib/libonnxruntime.so" ]]; then
    release=sherpa-onnx-v1.13.8-linux-aarch64-shared-cpu-lib
    archive=$data/downloads/$release.tar.bz2
    curl -fsSL --retry 2 -o "$archive" "https://github.com/k2-fsa/sherpa-onnx/releases/download/v1.13.8/$release.tar.bz2"
    printf 'fb98b80628a383909bf83626daca2e0d0ffc93bf1f7d222eaaa4282b388f072f  %s\n' "$archive" | sha256sum -c
    tar -xf "$archive" --wildcards --strip-components=2 -C "$data/lib" "$release/lib/libonnxruntime.so*"
fi

binary=$data/assets/pocket-tts/4.0.1/pocket-tts
if [[ ! -x "$binary" ]]; then
    release=pocket-tts-3.3.0-aarch64-unknown-linux-gnu
    archive=$data/downloads/$release.tar.gz
    curl -fsSL --retry 2 -o "$archive" "https://github.com/kyutai-labs/pocket-tts/releases/download/v4.0.1/$release.tar.gz"
    printf '2b9a727bffd86ea6d73370d675cbd91a7db118f11b7f5a60343c2d5da12b187a  %s\n' "$archive" | sha256sum -c
    tar -xf "$archive" --strip-components=1 -C "$(dirname "$binary")" "$release/pocket-tts" "$release/LICENSE"
fi
printf 'CPU synthesis runtime and native audio library are ready. See docs/armada.md for model files.\n'
