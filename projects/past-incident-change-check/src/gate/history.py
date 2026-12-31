"""The shop's git history, unpacked once from the bundle into a folder per commit that matters."""

import io
import os
import subprocess
import tarfile
from pathlib import Path

GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def git(*args, binary=False, input=None):
    done = subprocess.run(["git", *args], env={**os.environ, **GIT_ENV}, capture_output=True, input=input,
                          timeout=30, check=True)
    return done.stdout if binary else done.stdout.decode()


class History:
    def __init__(self, bundle, work, tags):
        self.work = Path(work)
        self.repo = self.work / "repo"
        git("clone", "-q", str(bundle), str(self.repo))
        self.head = self.export("HEAD")
        self.trees = {tag: (self.export(f"{tag}-broke"), self.export(f"{tag}-fixed")) for tag in tags}
        self.commits = {tag: (self.commit(f"{tag}-broke"), self.commit(f"{tag}-fixed")) for tag in tags}
        self.length = int(git("-C", str(self.repo), "rev-list", "--count", "HEAD"))

    def export(self, ref):
        target = self.work / "trees" / ref
        archive = git("-C", str(self.repo), "archive", ref, binary=True)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(target, filter="data")
        return target

    def commit(self, ref):
        sha, subject = git("-C", str(self.repo), "log", "-1", "--format=%h%n%s", ref).splitlines()
        return {"sha": sha, "subject": subject}
