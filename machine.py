"""Disposable Cua macOS Spaces, no guest egress and no LAN listeners."""
import contextlib
import json
import os
import shlex
import socket
import subprocess
import time
import uuid
from pathlib import Path

from installers import digest


def output(*args, timeout=90, env=None):
    return subprocess.check_output(args, text=True, timeout=timeout, env=env).strip()


class Machine:
    def __init__(self, image, scratch):
        self.name = "clab-" + uuid.uuid4().hex[:12]
        self.ref = "local:" + self.name
        self.image = image
        self.scratch = scratch
        self.tunnels = []
        self.do_env = dict(os.environ, CUA_HOME=str(scratch / "cua"), CUA_TELEMETRY="0")
        self.daemon = Path(os.environ.get("CUA_HOME", Path.home() / ".cua")) / "cua.sock"

    @contextlib.contextmanager
    def boot(self):
        print("Creating", self.ref, flush=True)
        try:
            output("cua", "spaces", "create", self.image, "--on", "local", "--name",
                   self.name, "--network", "none", "--no-relay", "--cpus", "4",
                   "--memory-mb", "8192", timeout=3600)
            self.check()
            yield self
        finally:
            for tunnel in self.tunnels:
                tunnel.terminate()
                try:
                    tunnel.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    tunnel.kill()
                    tunnel.wait()
            output("cua", "sb", "rm", "--force", self.ref, timeout=150)

    def check(self):
        info = json.loads(output("cua", "network", "show", self.ref, "--json"))
        if info["enforcement"] != "enforced" or info["settings"]["preset"] != "none":
            raise RuntimeError("Guest network is not isolated")

    def shell(self, command, timeout=90):
        return output("cua", "sb", "exec", "--timeout", str(timeout), self.ref, command,
                      timeout=timeout + 30)

    def sudo(self, cmd):
        # Stock Lume image uses the guest account name for initial setup.
        return self.shell(r'''printf "%s\n" "$(id -un)" | sudo -S -p "" ''' + cmd, 600)

    def put(self, path, guest):
        output("cua", "sb", "cp", str(path.resolve()), self.ref + ":" + guest, timeout=900)
        if self.shell("shasum -a 256 " + shlex.quote(guest)).split()[0] != digest(path):
            raise ValueError("Guest copy failed SHA-256 verification")

    def install(self, path, name):
        guest = "/Users/lume/" + name + ".pkg"
        self.put(path, guest)
        self.sudo("/usr/sbin/installer -pkg " + guest + " -target /")
        self.shell("rm " + guest)

    def action(self, *args):
        # Never select a target in the operator's persistent Cua configuration.
        return output("cua", "--daemon", str(self.daemon), "do", "--no-record",
                      *map(str, args), env=self.do_env, timeout=30)

    def select(self):
        self.action("switch", self.ref)
        if self.ref not in self.action("status"):
            raise RuntimeError("Wrong guest target")

    def forward(self, guest_port):
        with socket.socket() as tmp:
            tmp.bind(("127.0.0.1", 0))
            local = tmp.getsockname()[1]
        tunnel = subprocess.Popen(["cua", "sb", "port-forward", self.ref,
                                   f"{guest_port}:{local}"], stdout=subprocess.DEVNULL)
        self.tunnels.append(tunnel)
        until = time.monotonic() + 30
        while tunnel.poll() is None and time.monotonic() < until:
            listening = subprocess.run(["lsof", "-nP", "-a", "-p", str(tunnel.pid),
                                        f"-iTCP:{local}", "-sTCP:LISTEN", "-Fn"],
                                       text=True, stdout=subprocess.PIPE).stdout.splitlines()
            if [x for x in listening if x.startswith('n')] == [f"n127.0.0.1:{local}"]:
                return local
            time.sleep(0.25)
        raise RuntimeError("No private port forward to guest")

    def run(self, command, env, bundle, timeout):
        directory = "/Users/lume/ConsoleLab"
        self.shell("mkdir -p " + directory)
        if bundle:
            archive = self.scratch / "suite.zip"
            subprocess.run(["ditto", "-c", "-k", "--norsrc", str(bundle), str(archive)], check=True)
            self.put(archive, "/Users/lume/suite.zip")
            self.shell("ditto -x -k /Users/lume/suite.zip " + directory)
        script = ["set -e", "cd " + directory]
        script += ["export " + k + "=" + shlex.quote(v) for k, v in env.items()]
        script.append(command)
        return subprocess.run(["cua", "sb", "exec", "--timeout", str(timeout), self.ref,
                               "\n".join(script)], timeout=timeout + 45).returncode
