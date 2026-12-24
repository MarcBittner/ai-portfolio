"""Runs inside the sandbox child: lock the process down, then execute the untrusted file."""
import ctypes
import os
import resource
import struct
import sys
import traceback

LIMITS = {"cpu_seconds": 2, "memory_mb": 128, "file_kb": 256, "open_files": 32}
LOCKED = b"locked"

# read write close fstat newfstatat lseek pread64 getdents64 getcwd mmap munmap mprotect mremap madvise
# brk futex clock_nanosleep clock_gettime getrandom uname getpid getppid rt_sigaction rt_sigreturn exit_group
# x86-64 also: stat lstat (older C libraries)
CALLS = {
    "x86_64": (0xC000003E, 257, [
        0, 1, 3, 5, 262, 8, 17, 217, 79, 9, 11, 10, 25, 28,
        12, 202, 230, 228, 318, 63, 39, 110, 13, 15, 231, 4, 6]),
    "aarch64": (0xC00000B7, 56, [
        63, 64, 57, 80, 79, 62, 67, 61, 17, 222, 215, 226, 216, 233,
        214, 98, 115, 113, 278, 160, 172, 173, 134, 139, 94]),
}
LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 444, 445, 446
READ_FILE, READ_DIR, TRUNCATE = 1 << 2, 1 << 3, 1 << 14


def call_filter(arch: int, openat: int, calls: list[int]) -> list[bytes]:
    def op(code, jt, jf, k):
        return struct.pack("HBBI", code, jt, jf, k)

    load, equal, any_bit, ret, refuse, allow = 0x20, 0x15, 0x45, 0x06, 0x00050001, 0x7FFF0000
    # O_TRUNC empties a file even when it is opened for reading; Landlock does not judge O_PATH
    not_reading = os.O_ACCMODE | os.O_CREAT | os.O_TRUNC | os.O_PATH
    rules = [op(load, 0, 0, 4), op(equal, 1, 0, arch), op(ret, 0, 0, 0x80000000), op(load, 0, 0, 0)]
    rules += [op(equal, 0, 4, openat), op(load, 0, 0, 32), op(any_bit, 0, 1, not_reading),
              op(ret, 0, 0, refuse), op(ret, 0, 0, allow)]
    rules += [op(equal, len(calls) - i, 0, nr) for i, nr in enumerate(calls)]
    return rules + [op(ret, 0, 0, refuse), op(ret, 0, 0, allow)]


def readable() -> list[str]:
    """The folders of Python's library, its installed packages and the system libraries."""
    paths = ("/lib", "/lib64", "/usr/lib", os.path.join(sys.base_prefix, "lib"), "/usr/share/zoneinfo")
    return [p for p in paths if os.path.isdir(p)]


def lock_down(workdir: str, parent: int) -> None:
    """Landlock: read the run's own directory and the libraries, no more. seccomp: only the calls above."""
    machine = os.uname().machine
    if sys.platform != "linux" or machine not in CALLS:
        raise OSError("running code needs Linux on x86-64 or arm64")
    libc = ctypes.CDLL(None, use_errno=True)

    def must(value, what):
        if value < 0:
            raise OSError(ctypes.get_errno(), f"{what} could not be set")
        return value

    must(libc.prctl(1, 9, 0, 0, 0), "the end together with the service")
    if os.getppid() != parent:
        raise OSError("the service that asked for this run is gone")
    must(libc.prctl(4, 0, 0, 0, 0), "the ban on memory dumps")
    must(libc.prctl(38, 1, 0, 0, 0), "the ban on new privileges")

    version = must(libc.syscall(LANDLOCK_CREATE, None, 0, 1), "the file lock (Landlock)")
    if version < 3:
        raise OSError(f"the file lock needs Landlock version 3 (Linux 6.2 or later), "
                      f"this kernel has {version}")
    handled = TRUNCATE | (TRUNCATE - 1)
    # version 6 also keeps signals and abstract sockets inside the sandbox
    packed = struct.pack("QQQ", handled, 0, 3) if version >= 6 else struct.pack("Q", handled)
    attr = ctypes.create_string_buffer(packed, len(packed))
    ruleset = must(libc.syscall(LANDLOCK_CREATE, attr, len(packed), 0), "the file lock (Landlock)")
    for path in (*readable(), workdir):
        fd = os.open(path, os.O_PATH)
        rule = ctypes.create_string_buffer(struct.pack("=Qi", READ_FILE | READ_DIR, fd), 12)
        must(libc.syscall(LANDLOCK_ADD, ruleset, 1, rule, 0), "the file lock (Landlock)")
        os.close(fd)
    must(libc.syscall(LANDLOCK_RESTRICT, ruleset, 0), "the file lock (Landlock)")
    os.close(ruleset)

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]

    rules = call_filter(*CALLS[machine])
    program = Program(len(rules), b"".join(rules))
    must(libc.prctl(22, 2, ctypes.byref(program), 0, 0), "the call lock (seccomp)")
    for what, attempt in (("file", lambda: os.listdir("/")), ("call", lambda: os.kill(os.getpid(), 0))):
        try:
            attempt()
        except PermissionError:
            continue
        raise OSError(f"the {what} lock does not hold")


def main() -> None:
    workdir, report_fd, parent = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    os.chdir(workdir)
    for what, value in ((resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                        (resource.RLIMIT_AS, LIMITS["memory_mb"] << 20),
                        (resource.RLIMIT_FSIZE, LIMITS["file_kb"] << 10),
                        (resource.RLIMIT_NOFILE, LIMITS["open_files"]),
                        (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(what, (value, value))
    with open("main.py", encoding="utf-8") as handle:
        source = handle.read()
    try:
        lock_down(workdir, parent)
    except Exception as exc:
        os.write(report_fd, str(exc).encode()[:300])
        os._exit(1)
    os.write(report_fd, LOCKED)
    os.close(report_fd)
    sys.path.insert(0, workdir)
    try:
        exec(compile(source, "main.py", "exec"), {"__name__": "__main__"})
    except Exception as exc:
        traceback.print_exception(type(exc), exc, exc.__traceback__.tb_next)
        sys.exit(1)


if __name__ == "__main__":
    main()
