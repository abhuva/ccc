"""Preview, apply or undo one CCC code update. Does not manage services or user data."""

import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile, BadZipFile


PACKAGE = "src/voice_harness"
LIMIT = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=45)
    require(not result.returncode, "Git refused " + args[0] + ". Check the revision and checkout.")
    return result.stdout.decode("utf-8").strip()


def digest(path):
    result = hashlib.sha256()
    for file in sorted(path.rglob("*")):
        require(not file.is_symlink() and not getattr(file.lstat(), "st_reparse_tag", 0),
                "Package must not contain links.")
        name = file.relative_to(path)
        if "__pycache__" in name.parts or file.is_dir():
            continue
        require(file.is_file(), "Unexpected entry in package.")
        result.update(name.as_posix().encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return result.hexdigest()


def unpack(data, destination):
    with ZipFile(io.BytesIO(data)) as archive:
        require(sum(entry.file_size for entry in archive.infolist()) <= LIMIT, "Package too large.")
        for item in archive.infolist():
            if item.is_dir():
                continue
            require(item.orig_filename == item.filename, "Invalid archive entry.")
            name = PurePosixPath(item.filename).relative_to(PACKAGE)
            require(name.parts and all(part not in (".", "..") and re.fullmatch(r"[a-zA-Z0-9_.-]+", part)
                                       for part in name.parts), "Invalid package path.")
            path = destination.joinpath(*name.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as output:
                output.write(archive.read(item))
    require((destination / "__init__.py").is_file(), "Incomplete CCC package.")
    return json.loads((destination / "release.json").read_text("utf-8"))["ccc"]


@contextmanager
def locked(directory):
    directory.mkdir(exist_ok=True, mode=0o700)
    with (directory / "lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def record(path, data):
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temp, path)


def check_git(root):
    require(not git(root, "status", "--porcelain"), "Checkout has local changes.")
    return git(root, "rev-parse", "HEAD")


def rollback(root, receipt, state, apply):
    require(state.get("phase") in ("switching", "installed", "restoring"), "No pending rollback.")
    print("Restore", state["before"])
    if state["kind"] == "git":
        head = check_git(root)
        require(head in (state["before"], state["after"]), "Checkout moved since deployment.")
        if apply and head != state["before"]:
            git(root, "switch", "--no-overwrite-ignore", "--detach", state["before"])
    else:
        source = root / PACKAGE
        require(re.fullmatch("[a-f0-9]{32}", state["id"]), "Invalid backup reference.")
        folder = receipt.parent / state["id"]
        previous = folder / "previous"
        if previous.exists():
            require(digest(previous) == state["before"], "Backup changed.")
            if source.exists():
                require(digest(source) == state["after"], "Installed source changed.")
            if apply:
                record(receipt, dict(state, phase="restoring"))
                if source.exists():
                    source.rename(folder / "withdrawn")
                previous.rename(source)
        else:
            require(source.is_dir() and digest(source) == state["before"], "Backup unavailable.")
    if apply:
        record(receipt, dict(state, phase="restored"))


def deploy(root, *, commit=None, archive=None, sha256=None, undo=False, apply=False):
    root = root.resolve(strict=True)
    source = root / PACKAGE
    require(source.resolve() == source, "Use a physical package directory.")
    checkout = (root / ".git").exists()
    directory = Path(git(root, "rev-parse", "--absolute-git-dir")) / "ccc-updates" if checkout else root / ".ccc-updates"
    receipt = directory / "last.json"
    with locked(directory):
        state = json.loads(receipt.read_text("utf-8")) if receipt.exists() else {}
        if undo:
            return rollback(root, receipt, state, apply)
        require(state.get("phase") not in ("switching", "restoring"), "Resolve the interrupted update with rollback.")
        require((source / "__init__.py").is_file(), "No installed CCC package.")
        if checkout:
            require(commit and re.fullmatch("[0-9a-f]{40}", commit), "Specify a full local commit ID.")
            before = check_git(root)
            require(git(root, "rev-parse", "--verify", commit + "^{commit}") == commit, "Expected a commit.")
            git(root, "merge-base", "--is-ancestor", before, commit)
            version = json.loads(git(root, "show", commit + ":" + PACKAGE + "/release.json"))["ccc"]
            require(before != commit, "Already installed.")
            plan = dict(kind="git", before=before, after=commit)
        else:
            require(archive and sha256 and archive.stat().st_size <= LIMIT, "Specify a package ZIP and SHA-256.")
            data = archive.read_bytes()
            require(hashlib.sha256(data).hexdigest() == sha256.lower(), "Archive checksum mismatch.")
            with TemporaryDirectory(dir=directory) as tmp:
                version = unpack(data, Path(tmp))
                after = digest(Path(tmp))
            before = digest(source)
            require(before != after, "Already installed.")
            plan = dict(kind="package", before=before, after=after, id=uuid4().hex)
        print("CCC", version, plan["before"], "->", plan["after"], flush=True)
        if not apply:
            return
        if not checkout:
            folder = directory / plan["id"]
            folder.mkdir()
            unpack(data, folder / "next")
            require(digest(source) == before and digest(folder / "next") == after, "Package changed while staging.")
        record(receipt, dict(plan, phase="switching"))
        try:
            if checkout:
                require(check_git(root) == before, "Checkout moved.")
                git(root, "merge", "--ff-only", "--no-overwrite-ignore", "--no-autostash", commit)
                require(check_git(root) == commit, "Unexpected checkout after update.")
            else:
                source.rename(folder / "previous")
                (folder / "next").rename(source)
        except Exception:
            rollback(root, receipt, dict(plan, phase="switching"), True)
            raise
        record(receipt, dict(plan, phase="installed"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--commit")
    choice.add_argument("--archive", type=Path)
    choice.add_argument("--rollback", dest="undo", action="store_true")
    parser.add_argument("--sha256")
    parser.add_argument("--apply", action="store_true", help="Change code after stopping the affected services")
    args = parser.parse_args()
    try:
        deploy(**vars(args))
    except (OSError, ValueError, KeyError, BadZipFile, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Deployment stopped. {exc}\n")
    print("Code switch complete. Restart and verify services." if args.apply else "Preview only.")


if __name__ == "__main__":
    main()
