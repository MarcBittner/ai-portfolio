"""Runs inside the sandbox child: lock the process down, then execute the untrusted file."""
import ctypes
import json
import os
import platform
import resource
import struct
import sys
import traceback

LIMITS = {"cpu_seconds": 2, "memory_mb": 128, "file_kb": 256, "open_files": 32}
PRLIMIT64 = {"x86_64": 302, "aarch64": 261}

# syscall numbers per architecture: https://github.com/torvalds/linux/tree/master/arch
ARCH = {
    "x86_64": (0xC000003E, {
        "socket": 41, "socketpair": 53, "connect": 42, "execve": 59, "execveat": 322, "fork": 57,
        "vfork": 58, "clone": 56, "ptrace": 101, "mount": 165, "umount2": 166, "unshare": 272,
        "setns": 308, "bpf": 321, "kill": 62, "pidfd_open": 434, "process_vm_readv": 310,
        "process_vm_writev": 311, "keyctl": 250, "perf_event_open": 298, "io_uring_setup": 425,
        "tkill": 200, "tgkill": 234, "rt_sigqueueinfo": 129, "rt_tgsigqueueinfo": 297,
        "pidfd_send_signal": 424, "pidfd_getfd": 438, "userfaultfd": 323}),
    "aarch64": (0xC00000B7, {
        "socket": 198, "socketpair": 199, "connect": 203, "execve": 221, "execveat": 281, "clone": 220,
        "ptrace": 117, "mount": 40, "umount2": 39, "unshare": 97, "setns": 268, "bpf": 280,
        "kill": 129, "pidfd_open": 434, "process_vm_readv": 270, "process_vm_writev": 271,
        "keyctl": 219, "perf_event_open": 241, "io_uring_setup": 425,
        "tkill": 130, "tgkill": 131, "rt_sigqueueinfo": 138, "rt_tgsigqueueinfo": 240,
        "pidfd_send_signal": 424, "pidfd_getfd": 438, "userfaultfd": 282}),
}
CLONE3, CLONE_THREAD, EPERM, ENOSYS = 435, 0x10000, 1, 38


class _Filter(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]


def _libc():
    return ctypes.CDLL(None, use_errno=True)


def seccomp() -> str:
    arch = ARCH.get(platform.machine())
    if not arch:
        return "unavailable"
    audit, nr = arch

    def op(code, jt, jf, k):
        return struct.pack("HBBI", code, jt, jf, k)

    ld, jeq, jset, ret = 0x20, 0x15, 0x45, 0x06
    allow, kill = 0x7FFF0000, 0x80000000
    def deny(err):
        return op(ret, 0, 0, 0x00050000 | err)

    prog = [op(ld, 0, 0, 4), op(jeq, 1, 0, audit), op(ret, 0, 0, kill), op(ld, 0, 0, 0)]
    if audit == ARCH["x86_64"][0]:
        prog += [op(0x35, 0, 1, 0x40000000), deny(EPERM)]  # x32 numbers would bypass the list
    prog += [op(jeq, 0, 1, CLONE3), deny(ENOSYS)]  # glibc falls back to clone, whose flags we can read
    # threads are allowed, new processes are not
    prog += [op(jeq, 0, 4, nr["clone"]), op(ld, 0, 0, 16), op(jset, 1, 0, CLONE_THREAD), deny(EPERM),
             op(ret, 0, 0, allow)]
    # prlimit64 is allowed only on the process itself (pid 0)
    prog += [op(jeq, 0, 4, PRLIMIT64[platform.machine()]), op(ld, 0, 0, 16), op(jeq, 1, 0, 0), deny(EPERM),
             op(ret, 0, 0, allow)]
    for name, number in nr.items():
        if name != "clone":
            prog += [op(jeq, 0, 1, number), deny(EPERM)]
    prog.append(op(ret, 0, 0, allow))
    buf = ctypes.create_string_buffer(b"".join(prog))
    fprog = _Filter(len(prog), ctypes.cast(buf, ctypes.c_void_p))
    libc = _libc()
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        return "unavailable"
    return "enforced" if libc.prctl(22, 2, ctypes.byref(fprog), 0, 0) == 0 else "unavailable"


def landlock(workdir: str) -> str:
    """Filesystem allow-list, all read-only: interpreter, libraries and the run's own directory."""
    libc = _libc()
    if platform.machine() not in ARCH:
        return "unavailable"
    abi = libc.syscall(444, None, 0, 1)
    if abi < 1:
        return "unavailable"
    execute, write_file, read_file, read_dir = 1, 2, 4, 8
    handled = (1 << 13) - 1
    # ABI 6 also scopes signals and abstract sockets to the sandbox
    packed = struct.pack("QQQ", handled, 0, 3) if abi >= 6 else struct.pack("Q", handled)
    ruleset = libc.syscall(444, ctypes.create_string_buffer(packed, len(packed)), len(packed), 0)
    if ruleset < 0:
        return "unavailable"
    rules = [(p, execute | read_file | read_dir) for p in
             ("/usr", "/lib", "/lib64", sys.base_prefix)]
    rules.append((workdir, read_file | read_dir))
    rules.append(("/dev/null", read_file | write_file))
    for path, access in rules:
        if not os.path.exists(path):
            continue
        fd = os.open(path, os.O_PATH)
        if not os.path.isdir(path):
            access &= execute | write_file | read_file
        rule = ctypes.create_string_buffer(struct.pack("=Qi", access, fd))
        libc.syscall(445, ruleset, 1, rule, 0)
        os.close(fd)
    libc.prctl(38, 1, 0, 0, 0)
    ok = libc.syscall(446, ruleset, 0) == 0
    os.close(ruleset)
    return "enforced" if ok else "unavailable"


def main() -> None:
    workdir, report_fd = sys.argv[1], int(sys.argv[2])
    os.chdir(workdir)
    for what, value in ((resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                        (resource.RLIMIT_AS, LIMITS["memory_mb"] << 20),
                        (resource.RLIMIT_FSIZE, LIMITS["file_kb"] << 10),
                        (resource.RLIMIT_NOFILE, LIMITS["open_files"]),
                        (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(what, (value, value))
    with open("main.py", encoding="utf-8") as handle:
        source = handle.read()
    layers = {"landlock": landlock(workdir), "seccomp": seccomp()}
    os.write(report_fd, json.dumps(layers).encode())
    os.close(report_fd)
    if set(layers.values()) != {"enforced"} and os.environ.get("REQUIRE_SANDBOX") == "1":
        sys.exit("refusing to run untrusted code: kernel sandbox unavailable on this host")
    sys.path.insert(0, workdir)
    try:
        exec(compile(source, "main.py", "exec"), {"__name__": "__main__"})
    except Exception as exc:
        traceback.print_exception(type(exc), exc, exc.__traceback__.tb_next)
        sys.exit(1)


if __name__ == "__main__":
    main()
