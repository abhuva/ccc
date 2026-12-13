"""Read the granted Git snapshot without checking out the requested revision."""

import subprocess

from .review_contract import snapshot, valid_path


def committed_snapshot(repo, revision, task, paths):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.DEVNULL,
                                       timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    if not 1 <= len(paths) <= 32 or any(not valid_path(path) for path in paths):
        raise ValueError("Choose 1 to 32 exact Git paths using forward slashes.")
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip().decode("ascii")
    files = {}
    for path in paths:
        records = git("--literal-pathspecs", "ls-tree", "--full-tree", "-z", commit, "--", path)
        header, _, name = records.removesuffix(b"\x00").partition(b"\t")
        fields = header.split()
        if len(fields) != 3 or fields[0] not in {b"100644", b"100755"} or name != path.encode("utf-8"):
            raise ValueError(f"Select a committed regular file: {path}")
        object_id = fields[2].decode("ascii")
        if int(git("cat-file", "-s", object_id)) > 96 * 1024:
            raise ValueError(f"File exceeds the review limit: {path}")
        files[path] = git("cat-file", "blob", object_id).decode("utf-8")
    return snapshot({"revision": commit, "task": task, "files": files})
