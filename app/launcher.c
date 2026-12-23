/*
 * Fleet Audit CLI 0.2.1 — native macOS launcher (x86_64, minos 10.15).
 *
 * Normal libSystem-linked C (clang on estate macOS CI). 0.2.0 shipped
 * a no-libSystem raw-syscall Mach-O cross-built on Linux that had
 * never executed on macOS; it quit unexpectedly on GUI launch on the
 * Catalina rig (2026-12-22). 0.2.1 replaces that entry with the
 * ordinary C runtime, and CI executes this binary (--version,
 * --help, dry-run GUI path, sample report) before packaging — a
 * byte-only verifier never again passes a launcher.
 *
 * Behaviour (preserved from 0.2.0): the product is a command-line
 * tool, so the launcher runs the CLI where its output can be read:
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
 * performing it (rig diagnosis and the CI execution gate).
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int starts_with(const char *s, const char *prefix) {
    return strncmp(s, prefix, strlen(prefix)) == 0;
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

static int die(const char *msg) {
    fputs(msg, stderr);
    return 1;
}

int main(int argc, char **argv) {
    /* Locate Contents/Resources from argv[0] (../Contents/MacOS/<exe>). */
    const char *argv0 = (argc > 0 && argv[0]) ? argv[0] : "";
    const char *slash = strrchr(argv0, '/');
    if (!slash)
        return die("Fleet Audit CLI: cannot locate the app bundle from "
                   "argv[0]; launch Fleet Audit CLI.app or run it by "
                   "full path.\n");
    struct buf rb = { resources, sizeof resources, 0, 0 };
    for (const char *p = argv0; p < slash; p++) bputc(&rb, *p);
    bputs(&rb, "/../Resources");
    if (rb.overflow) return die("Fleet Audit CLI: bundle path too long.\n");

    struct buf ub = { run_cli, sizeof run_cli, 0, 0 };
    bputs(&ub, resources);
    bputs(&ub, "/run-cli.sh");
    struct buf cb = { command_file, sizeof command_file, 0, 0 };
    bputs(&cb, resources);
    bputs(&cb, "/Fleet-Audit-CLI.command");
    if (ub.overflow || cb.overflow)
        return die("Fleet Audit CLI: bundle path too long.\n");

    /* Filter LaunchServices -psn_ argument. */
    char *args[64];
    int nargs = 0;
    for (int i = 1; i < argc && nargs < 63; i++) {
        if (starts_with(argv[i], "-psn_")) continue;
        args[nargs++] = argv[i];
    }
    args[nargs] = NULL;

    const char *dry = getenv("FLEET_AUDIT_LAUNCHER_DRYRUN");
    int dryrun = dry && strcmp(dry, "1") == 0;
    int is_tty = isatty(STDOUT_FILENO);

    char *exec_argv[68];
    const char *exec_path;
    if (is_tty) {
        exec_path = "/bin/sh";
        exec_argv[0] = "/bin/sh";
        exec_argv[1] = run_cli;
        for (int i = 0; i < nargs; i++) exec_argv[2 + i] = args[i];
        exec_argv[2 + nargs] = NULL;
    } else if (nargs == 0) {
        exec_path = "/usr/bin/open";
        exec_argv[0] = "/usr/bin/open";
        exec_argv[1] = "-a";
        exec_argv[2] = "Terminal";
        exec_argv[3] = command_file;
        exec_argv[4] = NULL;
    } else {
        struct buf sb = { shell_storage, sizeof shell_storage, 0, 0 };
        bput_shell_quoted(&sb, run_cli);
        for (int i = 0; i < nargs; i++) {
            bputc(&sb, ' ');
            bput_shell_quoted(&sb, args[i]);
        }
        bputs(&sb, "; printf '\\nPress Return to close this window. '; "
                   "read _fac_x");
        struct buf ab = { script_storage, sizeof script_storage, 0, 0 };
        bputs(&ab, "tell application \"Terminal\"\nactivate\ndo script \"");
        bput_as_escaped(&ab, shell_storage);
        bputs(&ab, "\"\nend tell");
        if (sb.overflow || ab.overflow)
            return die("Fleet Audit CLI: arguments too long.\n");
        exec_path = "/usr/bin/osascript";
        exec_argv[0] = "/usr/bin/osascript";
        exec_argv[1] = "-e";
        exec_argv[2] = script_storage;
        exec_argv[3] = NULL;
    }

    if (dryrun) {
        for (int i = 0; exec_argv[i]; i++)
            printf("%s\n", exec_argv[i]);
        return 0;
    }

    execv(exec_path, exec_argv);
    return die("Fleet Audit CLI: could not start Terminal to run the "
               "report.\n");
}
