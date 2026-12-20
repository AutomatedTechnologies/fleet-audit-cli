/*
 * Fleet Audit CLI 0.2.0 — native macOS launcher (x86_64, minos 10.15).
 *
 * No libc, no libSystem: raw BSD syscalls only, so the bundle's main
 * executable is a real Mach-O whose identity is Fleet Audit CLI, never
 * a shell or a Java runtime. The product is a command-line tool, so
 * the launcher's whole job is to run the CLI where its output can be
 * read:
 *
 *   - stdout is a terminal (run from a shell): exec run-cli.sh with
 *     the caller's arguments; exit codes propagate exactly.
 *   - GUI launch, no arguments (Finder / JavaDistro Launch): open
 *     Terminal on Fleet-Audit-CLI.command, which runs the sample
 *     fleet report. Never opens a folder.
 *   - GUI launch with arguments (open --args <csv>): ask Terminal via
 *     osascript to run run-cli.sh with those exact arguments.
 *
 * Java 17+ is required and not bundled; run-cli.sh finds it or prints
 * a plain error in the Terminal window.
 *
 * FLEET_AUDIT_LAUNCHER_DRYRUN=1 prints the chosen exec instead of
 * performing it (rig diagnosis).
 */

typedef unsigned long size_t;

/* The compiler may synthesize calls to these; provide them so the
 * executable links with no libSystem at all. */
size_t strlen(const char *s) {
    size_t n = 0;
    while (s[n]) n++;
    return n;
}
void *memcpy(void *dst, const void *src, size_t n) {
    char *d = dst;
    const char *s = src;
    for (size_t i = 0; i < n; i++) d[i] = s[i];
    return dst;
}
void *memset(void *dst, int c, size_t n) {
    char *d = dst;
    for (size_t i = 0; i < n; i++) d[i] = (char)c;
    return dst;
}

#define SYS_exit   0x2000001L
#define SYS_write  0x2000004L
#define SYS_execve 0x200003bL
#define SYS_ioctl  0x2000036L

#define TIOCGWINSZ 0x40087468UL

static long sys3(long n, long a, long b, long c) {
    long r;
    __asm__ volatile("syscall" : "=a"(r)
                     : "a"(n), "D"(a), "S"(b), "d"(c)
                     : "rcx", "r11", "memory");
    return r;
}

static void die(const char *msg) {
    size_t len = 0;
    while (msg[len]) len++;
    sys3(SYS_write, 2, (long)msg, (long)len);
    sys3(SYS_exit, 1, 0, 0);
    __builtin_unreachable();
}

static size_t slen(const char *s) {
    size_t n = 0;
    while (s[n]) n++;
    return n;
}

static int starts_with(const char *s, const char *prefix) {
    while (*prefix) {
        if (*s++ != *prefix++) return 0;
    }
    return 1;
}

static int streq(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return *a == *b;
}

/* Bounded string builder; overflow is a plain failure, never truncation. */
struct buf { char *p; size_t cap; size_t len; int overflow; };

static void bputc(struct buf *b, char c) {
    if (b->len + 1 >= b->cap) { b->overflow = 1; return; }
    b->p[b->len++] = c;
    b->p[b->len] = 0;
}

static void bputs(struct buf *b, const char *s) {
    while (*s) bputc(b, *s++);
}

/* Append s as a single-quoted shell word. */
static void bput_shell_quoted(struct buf *b, const char *s) {
    bputc(b, '\'');
    for (; *s; s++) {
        if (*s == '\'') bputs(b, "'\\''");
        else bputc(b, *s);
    }
    bputc(b, '\'');
}

/* Append s escaped for an AppleScript double-quoted string. */
static void bput_as_escaped(struct buf *b, const char *s) {
    for (; *s; s++) {
        if (*s == '"' || *s == '\\') bputc(b, '\\');
        bputc(b, *s);
    }
}

static char resources[4096];
static char run_cli[4096];
static char command_file[4096];
static char script_storage[16384];
static char shell_storage[8192];

int main(int argc, char **argv, char **envp) {
    /* Locate Contents/Resources from argv[0] (…/Contents/MacOS/<exe>). */
    const char *argv0 = (argc > 0 && argv[0]) ? argv[0] : "";
    long slash = -1;
    for (long i = 0; argv0[i]; i++)
        if (argv0[i] == '/') slash = i;
    if (slash < 0)
        die("Fleet Audit CLI: cannot locate the app bundle from argv[0]; "
            "launch Fleet Audit CLI.app or run it by full path.\n");
    struct buf rb = { resources, sizeof resources, 0, 0 };
    for (long i = 0; i < slash; i++) bputc(&rb, argv0[i]);
    bputs(&rb, "/../Resources");
    if (rb.overflow) die("Fleet Audit CLI: bundle path too long.\n");

    struct buf ub = { run_cli, sizeof run_cli, 0, 0 };
    bputs(&ub, resources);
    bputs(&ub, "/run-cli.sh");
    struct buf cb = { command_file, sizeof command_file, 0, 0 };
    bputs(&cb, resources);
    bputs(&cb, "/Fleet-Audit-CLI.command");
    if (ub.overflow || cb.overflow)
        die("Fleet Audit CLI: bundle path too long.\n");

    /* Filter LaunchServices -psn_… argument. */
    char *args[64];
    int nargs = 0;
    for (int i = 1; i < argc && nargs < 63; i++) {
        if (starts_with(argv[i], "-psn_")) continue;
        args[nargs++] = argv[i];
    }
    args[nargs] = 0;

    int dryrun = 0;
    for (char **e = envp; e && *e; e++)
        if (streq(*e, "FLEET_AUDIT_LAUNCHER_DRYRUN=1")) dryrun = 1;

    char winsz[16];
    int is_tty = sys3(SYS_ioctl, 1, (long)TIOCGWINSZ, (long)winsz) == 0;

    char *exec_argv[68];
    const char *exec_path;
    if (is_tty) {
        exec_path = "/bin/sh";
        exec_argv[0] = "/bin/sh";
        exec_argv[1] = run_cli;
        for (int i = 0; i < nargs; i++) exec_argv[2 + i] = args[i];
        exec_argv[2 + nargs] = 0;
    } else if (nargs == 0) {
        exec_path = "/usr/bin/open";
        exec_argv[0] = "/usr/bin/open";
        exec_argv[1] = "-a";
        exec_argv[2] = "Terminal";
        exec_argv[3] = command_file;
        exec_argv[4] = 0;
    } else {
        struct buf sb = { shell_storage, sizeof shell_storage, 0, 0 };
        bput_shell_quoted(&sb, run_cli);
        for (int i = 0; i < nargs; i++) {
            bputc(&sb, ' ');
            bput_shell_quoted(&sb, args[i]);
        }
        bputs(&sb, "; printf '\\nPress Return to close this window. '; read _fac_x");
        struct buf ab = { script_storage, sizeof script_storage, 0, 0 };
        bputs(&ab, "tell application \"Terminal\"\nactivate\ndo script \"");
        bput_as_escaped(&ab, shell_storage);
        bputs(&ab, "\"\nend tell");
        if (sb.overflow || ab.overflow)
            die("Fleet Audit CLI: arguments too long.\n");
        exec_path = "/usr/bin/osascript";
        exec_argv[0] = "/usr/bin/osascript";
        exec_argv[1] = "-e";
        exec_argv[2] = script_storage;
        exec_argv[3] = 0;
    }

    if (dryrun) {
        for (int i = 0; exec_argv[i]; i++) {
            sys3(SYS_write, 1, (long)exec_argv[i], (long)slen(exec_argv[i]));
            sys3(SYS_write, 1, (long)"\n", 1);
        }
        sys3(SYS_exit, 0, 0, 0);
    }

    sys3(SYS_execve, (long)exec_path, (long)exec_argv, (long)envp);
    die("Fleet Audit CLI: could not start Terminal to run the report.\n");
}
