"""Disposable, network-less containers. Generated code never runs on the host."""
from __future__ import annotations

import io
import re
import shlex
import subprocess
import tarfile
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from .stacks import REPORT, Stack


class SandboxUnavailable(RuntimeError):
    pass


@dataclass
class RunResult:
    exit_code: int
    output: str
    tests: int = 0
    failed: int = 0
    skipped: int = 0
    outcomes: list[tuple[str, bool]] = field(default_factory=list)  # bench stacks only, in the order of the report

    @property
    def green(self) -> bool:
        return self.exit_code == 0 and self.tests > 0 and self.failed == 0


def parse_junit(xml: str) -> tuple[int, int, int]:
    """(tests, failed, skipped) from a JUnit report, whatever its nesting."""
    if not xml.strip() or "<!DOCTYPE" in xml or "<!ENTITY" in xml:
        return 0, 0, 0
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return 0, 0, 0
    cases = list(root.iter("testcase"))
    failed = sum(1 for c in cases if c.find("failure") is not None or c.find("error") is not None)
    skipped = sum(1 for c in cases if c.find("skipped") is not None)
    return len(cases), failed, skipped


# The two readers below are the bench's own (`unittestOutcomes` and `tapOutcomes` of the extension), rule for
# rule: what they cannot read, the bench counts as a failed test.
_UNITTEST_LINE = re.compile(r"^(test_\w+) \([^)]*\)\s*\.\.\.\s?(.*)$", re.ASCII)
_UNITTEST_SAID = re.compile(r"^(ok|FAIL|ERROR|skipped.*)$")
_TAP_LINE = re.compile(r"^\s*(not )?ok \d+ - (.+?)\s*(?:#.*)?$", re.MULTILINE)


def unittest_outcomes(output: str) -> list[tuple[str, bool]]:
    """(name, passed) of each test in unittest's verbose report."""
    outcomes, waiting = [], ""
    for line in re.split(r"\r?\n", output):
        if started := _UNITTEST_LINE.match(line):
            waiting = started[1]
            if said := _UNITTEST_SAID.match(started[2]):
                outcomes.append((waiting, said[1] == "ok"))
                waiting = ""
        elif waiting and (said := _UNITTEST_SAID.match(line.strip())):
            outcomes.append((waiting, said[1] == "ok"))
            waiting = ""
    return outcomes


def tap_outcomes(output: str) -> list[tuple[str, bool]]:
    """(name, passed) of each test in Node's TAP report."""
    return [(m[2], m[1] is None) for m in _TAP_LINE.finditer(output)]


def read_outcomes(runner: str, output: str) -> list[tuple[str, bool]]:
    return unittest_outcomes(output) if runner == "unittest" else tap_outcomes(output)


def bench_result(runner: str, exit_code: int, log: str) -> RunResult:
    """A run of hidden tests, read as the bench reads it."""
    outcomes = read_outcomes(runner, log)
    skipped = len(re.findall(r"^\s*(?:not )?ok \d+ - .*# (?:SKIP|TODO)\b", log, re.MULTILINE)) if runner == "node-test" else 0
    return RunResult(exit_code, log[-6000:], len(outcomes), sum(not ok for _, ok in outcomes), skipped, outcomes)


def _archive(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for path, content in files.items():
            data = content.encode()
            info = tarfile.TarInfo(path)
            info.size, info.mode = len(data), 0o644
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class DockerSandbox:
    def __init__(self, timeout: int = 90, memory: str = "1g", cpus: float = 2.0):
        self.timeout, self.memory, self.cpus = timeout, memory, cpus

    def _docker(self, *args: str, data: bytes | None = None, timeout: int = 60) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["docker", *args], input=data, capture_output=True, timeout=timeout)
        except FileNotFoundError as exc:
            raise SandboxUnavailable("docker CLI not found") from exc

    def image_id(self, image: str) -> str:
        proc = self._docker("image", "inspect", "-f", "{{.Id}}", image)
        if proc.returncode != 0:
            raise SandboxUnavailable(f"image {image} unavailable: {proc.stderr.decode()[:300]}")
        return proc.stdout.decode().strip()

    def available(self, image: str) -> bool:
        try:
            self.image_id(image)
            return True
        except (SandboxUnavailable, subprocess.TimeoutExpired):
            return False

    def session(self, stack: Stack, files: dict[str, str]) -> "Session":
        return Session(self, stack, files)


class Session:
    def __init__(self, box: DockerSandbox, stack: Stack, files: dict[str, str]):
        self.box, self.stack = box, stack
        self.files = {**files, **stack.harness}   # trusted harness files always win
        self.name = f"codeforge-{uuid.uuid4().hex[:12]}"

    def __enter__(self) -> "Session":
        b, s = self.box, self.stack
        assert s.image
        uid, gid = s.user.split(":")
        proc = b._docker(
            "run", "-d", "--rm", "--name", self.name, "--network", "none", "--read-only",
            "--user", s.user, "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", "512", "--memory", b.memory, "--memory-swap", b.memory, "--cpus", str(b.cpus),
            "--tmpfs", f"/tmp:rw,nosuid,size={s.tmpfs_mb}m,uid={uid},gid={gid}",
            "--tmpfs", f"/work:rw,nosuid,exec,size=128m,uid={uid},gid={gid}",
            "--workdir", "/work", "--env", "HOME=/tmp", "--env", "NO_COLOR=1", "--env", "FORCE_COLOR=0",
            "--env", "PGOPTIONS=-c client_min_messages=warning", s.image, "sleep", "900",
        )
        if proc.returncode != 0:
            raise SandboxUnavailable(proc.stderr.decode()[:500])
        try:
            self.write(self.files)
        except Exception:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_) -> None:
        self.box._docker("rm", "-f", self.name)

    def write(self, files: dict[str, str]) -> None:
        proc = self.box._docker("exec", "-i", self.name, "tar", "-xf", "-", "-C", "/work", data=_archive(files))
        if proc.returncode != 0:
            raise SandboxUnavailable("could not copy files: " + proc.stderr.decode()[:300])

    def read(self, path: str) -> str:
        proc = self.box._docker("exec", self.name, "cat", "--", path)
        return proc.stdout.decode(errors="replace") if proc.returncode == 0 else ""

    def run(self, command: str, sol: list[str] | None = None, everything: list[str] | None = None) -> RunResult:
        command = (command.replace("{sol}", " ".join(map(shlex.quote, sol or [])))
                   .replace("{all}", " ".join(map(shlex.quote, everything or []))))
        limit = self.box.timeout
        wrapped = (f"rm -f {REPORT}; timeout -k 5 {limit} sh -c {shlex.quote(command)} >/tmp/out.log 2>&1; "
                   "rc=$?; tail -c 6000 /tmp/out.log; exit $rc")
        try:
            proc = self.box._docker("exec", self.name, "sh", "-c", wrapped, timeout=limit + 20)
        except subprocess.TimeoutExpired:
            return RunResult(124, "timed out")
        return RunResult(proc.returncode, proc.stdout.decode(errors="replace"))

    def log(self) -> str:
        """The whole report of the last command: `run` returns its end only."""
        proc = self.box._docker("exec", self.name, "sh", "-c", "head -c 2000000 /tmp/out.log 2>/dev/null")
        return proc.stdout.decode(errors="replace")

    def test(self) -> RunResult:
        result = self.run(self.stack.test)
        if self.stack.bench:
            return bench_result(self.stack.bench, result.exit_code, self.log())
        report = self.box._docker("exec", self.name, "sh", "-c", f"head -c 2000000 {REPORT} 2>/dev/null")
        result.tests, result.failed, result.skipped = parse_junit(report.stdout.decode(errors="replace"))
        return result
