"""First launch of onPC in a fresh, isolated stock macOS guest."""
import shlex
import time


def load_show(vm, show, version):
    """Load a private copy in an empty onPC and read its name back from MA."""
    family = ".".join(version.split(".")[:3])
    folder = f"/Users/lume/MALightingTechnology/gma3_{family}/shared/shows"
    vm.shell(f"test -d {folder}")
    vm.shell(f"test ! -e {folder}/Lab.show")
    vm.shell(f"cp {shlex.quote(show)} {folder}/Lab.show")
    vm.shell(r'''/usr/bin/expect <<'TERMINAL'
set timeout 30
log_user 0
proc ready {} {
    expect {
        -re {Admin[^\r\n]*\[Fixture\][^\r\n]*>} {}
        timeout {exit 2}
        eof {exit 3}
    }
}
spawn -noecho "/Applications/grandMA3 Terminal VERSION.app/Contents/MacOS/app_terminal"
expect {
    "Unconnected>" {}
    timeout {exit 4}
    eof {exit 5}
}
send -- "cmdline 127.0.0.1\r"
ready
send -- "LoadShow \"Lab\" /NoSave /NC\r"
expect {
    -re {OK[^\r\n]*LoadShow} {}
    timeout {exit 6}
    eof {exit 7}
}
ready
after 5000
send -- "Lua \"if Root().MANetSocket:Get('ShowFile')=='Lab' then Printf('LAB:'..'LOADED') end\"\r"
expect {
    "LAB:LOADED" {}
    timeout {exit 8}
    eof {exit 9}
}
send -- "exit\r"
expect eof
TERMINAL'''.replace("VERSION", version), 150)
    print("Confirmed onPC show Lab", flush=True)


def start(vm, app):
    vm.select()
    launch = "open " + shlex.quote(app)
    vm.shell(launch)
    time.sleep(18)
    # Ask LaunchServices to focus the guest app once startup has finished.
    vm.shell(launch)
    vm.action("click", 570, 356)  # guest local-network consent; egress remains off
    time.sleep(1)
    vm.action("move", 560, 380)
    for _ in range(8):
        vm.action("scroll", "down", 600)
    # onPC needs a held press, not an instantaneous pointer click.
    vm.action("drag", 965, 90, 968, 92)
    time.sleep(3)
    vm.action("drag", 830, 93, 834, 97)
    time.sleep(4)
    vm.shell("pgrep -x app_gma3")
