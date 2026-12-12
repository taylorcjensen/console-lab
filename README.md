# Console Lab

Run a trusted command against a real lighting application in a disposable macOS VM.
The application runs in the guest, not on the operator’s desktop. The command can
run on the host, in the guest, or in both places. The guest command runs first. No console, dongle, or production network is needed for the Eos smoke test.

## Requirements

- An Apple silicon Mac authorized to run macOS guests. The tested image is
  `macos:26`, build `25F84`, with the stock 1024 × 768 display and account.
- Python 3.9 or later, macOS system tools, and [Cua Spaces](https://cua.ai/)
  with Lume and the network gateway. Tested with Cua 0.31.13 and Lume 0.10.0.
- A trusted local Cua daemon. Run `cua runtime setup lume` and `cua runtime doctor`.
  If required, allow the Cua daemon to use Local Network in macOS Privacy & Security.
  If the CLI cannot find the gateway, start the daemon with
  `CUA_NETGW="/Applications/Cua Spaces.app/Contents/MacOS/cua-netgw" cua daemon start`.
- Permission to download, install and use each product in a VM. Read the
  [ETC terms](https://www.etcconnect.com/licenses/), [MA terms](https://www.malighting.com/files/malighting/user_upload/Rechtstexte/EULA.pdf)
  and applicable Apple licenses. Pass `--accept-licenses` only if you agree and have
  the required rights. This authorizes automated acceptance, including Rosetta
  for Eos. A download listing is not evidence of VM compatibility or permission.

## Eos

Run commands from this repository, or use the absolute path to `console-lab`
from another project. Use a trusted test show. The host command inherits your
shell environment and current directory.

```sh
./console-lab versions eos
./console-lab create concert-339 eos 3.3.9.25 --accept-licenses \
  --show "/path/to/Concert.esf3d" --suite examples --guest 'sh check.sh' \
  --host 'python3 probe.py "$LAB_PORT"'
./console-lab tags
./console-lab run concert-339 --accept-licenses \
  --show "/path/to/Concert.esf3d" --host 'my-test --host "$LAB_HOST" --port "$LAB_PORT"'
```

The Eos loader selects **Offline w/viz**. It verifies this mode in the Eos log.
It enables OSC input and output and opens a verified copy as `Lab.esf3d`.
It requires a nonce echo, the exact OSC version and the guest show path on TCP
3032 (OSC 1.0 packet-length headers). The show title can differ from the filename.
Use a show that permits OSC RX and TX. A different first-run dialog or console
layout can stop setup. The built-in loader targets 3.3.9.25, not every release in
[ETC’s catalog](https://www.etcconnect.com/All-Eos-Software/).

## grandMA3

```sh
./console-lab versions ma3
./console-lab create onpc-2511 ma3 2.5.1.1 --accept-licenses \
  --guest 'test -d "$LAB_APP"'
```

The onPC adapter installs and starts the Mac version from
[MA Lighting](https://www.malighting.com/downloads/products/grandma3/).
It targets the 2.5.1.1 first-run screens. It does not enable stage output or join
a session. With `--show FILE.show`, it uses the matching MA Terminal and checks
the loaded name in onPC. Without a show, it leaves the new show in place.
Use a guest suite to import a test plugin and verify the listener before a host
command. Specify `--port` for a guest service. There is no universal MA test
protocol. Use `--setup` for a custom show loader.

## Runner contract

- `create TAG PRODUCT VERSION` fetches the publisher's ZIP, checks the Apple
  installer signature, publisher team and Gatekeeper assessment, then checks the
  installed build. Supply `--sha256 HEX` to require a known ZIP digest. A tag
  records the verified recipe, not a saved VM, test result, show or suite.
- `run TAG` downloads again and checks the pinned archive, macOS build and application
  build. A replaced or withdrawn download can prevent replay. Select a new tag
  for a changed release. The first boot downloads a large macOS image. Cua can
  keep a base image locally. No vendor binaries are included here.
- `--suite DIR` copies the contents of a self-contained directory to
  `/Users/lume/ConsoleLab`. Include your test suite, built executables, supporting
  files and any installers. Use `--guest 'sh start.sh'` to install or launch them.
  The guest has no Internet access. Do not include secrets, signing keys or symlinks.
- `--setup CMD` replaces the built-in launcher **after** installation and show
  staging, **before** suite upload. It must open the application and verify the
  show itself. For example, call an executable already installed in the guest.
- `--host CMD` runs after guest success. The default Eos port is 3032. Use
  `--port N` to forward a different guest TCP port. The forward is on host
  loopback only. No UDP, LAN bridge or persistent remote service is provided.
- Both commands get `LAB_PRODUCT`, `LAB_VERSION`, `LAB_TAG`, `LAB_APP` and
  `LAB_SHOW` (guest paths), `LAB_HOST=127.0.0.1` and `LAB_PORT` (guest port inside
  the VM, ephemeral forward on the host). Keep the host command running for the
  life of the lease. The default command timeout is 900 seconds; set `--timeout`
  to change it. A nonzero guest status prevents the host command.
- Reports and tags are local in `~/.console-lab/{runs,tags}`. Set `CONSOLE_LAB_HOME`
  to use another directory. Reports contain digests and timings, not stdout.
  Send guest results to stdout or collect them in the host command. The runner
  deletes its VM on exit. After a host crash, check `cua spaces list` and remove
  only your orphaned `local:clab-...` with `cua sb rm --force local:NAME`.
- Run only trusted inputs. Loopback limits access to the Mac, not to one process.
  Cua management and guest services are outside the application network boundary.
  Do not expose a production show or use this as an untrusted CI executor.
