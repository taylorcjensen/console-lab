"""Bootstrap ETCnomad in a fresh stock 1024 × 768 guest; verify over OSC."""
import secrets
import shlex
import socket
import time

from probe import receive, send, string


def identify(port, timeout=4):
    token = secrets.token_hex(12)
    with socket.create_connection(("127.0.0.1", port), timeout) as sock:
        send(sock, "/eos/ping", token)
        send(sock, "/eos/get/version")
        send(sock, "/eos/get/show/path")
        deadline = time.monotonic() + timeout
        replies = {}
        while time.monotonic() < deadline:
            packet = receive(sock, deadline)
            address, _, _ = packet.partition(b"\0")
            if address not in (b"/eos/out/ping", b"/eos/out/get/version", b"/eos/out/get/show/path"):
                continue
            fields = packet[len(string(address.decode())):]
            tags = fields.partition(b"\0")[0].decode()
            if not tags.startswith(",s"):
                raise ValueError("Unexpected Eos reply type")
            value = fields[len(string(tags)):].partition(b"\0")[0].decode()
            replies[address] = value
            if len(replies) == 3 and replies[b"/eos/out/ping"] == token:
                return replies[b"/eos/out/get/version"], replies[b"/eos/out/get/show/path"]
    raise TimeoutError("Missing Eos identity")


def wait_identity(port, version, path, timeout):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            actual, loaded = identify(port)
        except OSError:
            time.sleep(1)
            continue
        if actual != version:
            raise ValueError(f"Expected Eos {version}, got {actual}")
        if loaded == path:
            return True
        if loaded:
            raise ValueError("Eos loaded a different show")
        time.sleep(1)
    return False


def keys(port, *names):
    # Dedicated third-party port uses SLIP even when 3032 uses length headers.
    with socket.create_connection(("127.0.0.1", port), 5) as client:
        for name in names:
            client.sendall(b"\xc0" + string("/eos/key/" + name) + string(",") + b"\xc0")
        time.sleep(1)


def start(vm, app, version, show):
    vm.select()
    vm.shell("open " + shlex.quote(app))
    time.sleep(7)
    # Only drive the welcome screen inside this isolated VM.
    vm.action("click", 314, 410)  # Eos, not Element
    time.sleep(2)
    vm.action("click", 630, 309)  # Offline w/viz, never Primary
    time.sleep(2)
    vm.action("click", 562, 465)  # Visualizer-only confirmation
    vm.shell("""for n in {1..60}; do
        if grep -q 'Status Changed: .* -> Offline w/viz' "$HOME/Library/Application Support/ETC/Eos/OnyxConsole.log" 2>/dev/null; then exit 0; fi
        sleep 2
    done
    exit 1""", 135)
    time.sleep(6)
    plh = vm.forward(3032)
    control = vm.forward(3037)
    if not wait_identity(plh, version, "", 3):
        print("Enabling OSC RX/TX", flush=True)
        keys(control, "displays")
        for x, y in [(758, 690), (53, 406), (566, 246), (202, 345), (381, 345)]:
            vm.action("click", x, y)
            time.sleep(0.5)
        if not wait_identity(plh, version, "", 12):
            raise RuntimeError("Eos did not enable OSC 1.0")
    print("Opening show", flush=True)
    keys(control, "live", "clear", "displays", "displays")
    vm.action("click", 559, 345)  # expand File independently of keyboard focus
    for action, x, y in [("click", 590, 421), ("click", 624, 445),
                         ("dclick", 722, 472), ("click", 80, 504), ("click", 80, 504)]:
        vm.action(action, x, y)
        time.sleep(0.7)
    if not wait_identity(plh, version, show, 50):
        raise RuntimeError("Show path not confirmed; check that this show enables OSC RX/TX")
    print("Confirmed OSC version and show path", flush=True)
    return plh
