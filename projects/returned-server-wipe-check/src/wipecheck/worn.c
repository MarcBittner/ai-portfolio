/* A worn disk for the demo, loaded into shred with LD_PRELOAD: writes to the blocks
 * listed in WORN_BLOCKS of the file WORN_DISK report success and store nothing.
 * Every other byte is written normally. Nothing needs special rights. */
#define _GNU_SOURCE
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

#define BLOCK 4096

static int is_worn(off_t block) {
    const char *p = getenv("WORN_BLOCKS");
    while (p && *p) {
        char *end;
        long n = strtol(p, &end, 10);
        if (end == p) break;
        if (n == block) return 1;
        p = *end ? end + 1 : end;
    }
    return 0;
}

static int is_target(int fd) {
    const char *path = getenv("WORN_DISK");
    struct stat a, b;
    if (!path || fstat(fd, &a) || stat(path, &b)) return 0;
    return a.st_dev == b.st_dev && a.st_ino == b.st_ino;
}

ssize_t write(int fd, const void *buf, size_t count) {
    off_t at;
    if (!is_target(fd) || (at = lseek(fd, 0, SEEK_CUR)) < 0) return syscall(SYS_write, fd, buf, count);
    size_t done = 0;
    while (done < count) {
        off_t pos = at + done;
        size_t part = BLOCK - pos % BLOCK;
        if (part > count - done) part = count - done;
        if (!is_worn(pos / BLOCK)) {
            ssize_t n = syscall(SYS_pwrite64, fd, (const char *)buf + done, part, pos);
            if (n <= 0) return done ? (ssize_t)done : n;
            part = n;
        }
        done += part;
        lseek(fd, at + done, SEEK_SET);
    }
    return done;
}
