#!/usr/bin/env python3
"""Assemble Fleet Audit CLI.app + deterministic zip; identity gate and,
on macOS, EXECUTION gate.

0.2.1 remedy: 0.2.0's launcher was a no-libSystem raw-syscall Mach-O
cross-built on Linux, verified by bytes only, never executed on macOS;
it quit unexpectedly on GUI launch on the Catalina rig (2026-12-22).
This build links libSystem normally (clang, -mmacosx-version-min=
10.15, ad-hoc signed) and, on macOS CI, executes the shipped binary
before packaging: --version and --help through a pty (tty path),
FLEET_AUDIT_LAUNCHER_DRYRUN=1 GUI paths (no-args Terminal open and
args osascript), and the sample report through the launcher. Any
failure fails the build closed. Standing gate for CLI-launcher
bundles: launcher execution on macOS CI, never byte-only verification.

Linux: portable gates only, placeholder executable — the Mach-O is a
macOS CI product and is never shipped from a Linux build.
"""
import hashlib, io, os, plistlib, pty, shutil, struct, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.2.1"; NAME = "Fleet Audit CLI"; EXE = "Fleet Audit CLI"
BUNDLE_ID = "com.detroitautomationacademy.fleet-audit-cli"; MINOS = "10.15"
DIST = ROOT / "dist"; APP = DIST / f"{NAME}.app"
TOP = f"Fleet-Audit-CLI-{VERSION}"
ZIP = DIST / f"{TOP}.zip"
PASS = FAIL = 0

def gate(name, ok, detail=""):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} {detail}")
    else: FAIL += 1; print(f"FAIL {name} {detail}")

def run(*args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)

def find_jdk():
    cands = []
    if os.environ.get("JAVA_HOME"):
        cands.append(Path(os.environ["JAVA_HOME"]) / "bin")
    cands.append(Path.home() / "workspace/tools/jdk-21.0.13.1+2/bin")
    for d in cands:
        if (d / "javac").exists() and (d / "java").exists():
            return str(d / "java"), str(d / "javac")
    java, javac = shutil.which("java"), shutil.which("javac")
    if java and javac:
        return java, javac
    return None, None

def zip_bytes(entries, date=(2026, 12, 22, 0, 0, 0)):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name, date)
            info.create_system = 3
            info.external_attr = (mode & 0xFFFF) << 16
            info.compress_type = (zipfile.ZIP_STORED if name.endswith("/")
                                  else zipfile.ZIP_DEFLATED)
            z.writestr(info, data)
    return buf.getvalue()

def build_jar(java, javac, work):
    srcs = sorted((ROOT / "src").rglob("*.java"))
    main_src = (ROOT / "src/main/java/academy/fleet/Main.java").read_text()
    gate("main-version", f'VERSION = "{VERSION}"' in main_src)
    classes = work / "classes"; classes.mkdir(parents=True)
    r = run(javac, "-encoding", "UTF-8", "--release", "17",
            "-d", str(classes), *[str(s) for s in srcs])
    gate("javac", r.returncode == 0, r.stderr.strip()[:300])
    if r.returncode: return None
    sample = (ROOT / "data/devices.csv").read_bytes()
    (classes / "devices.csv").write_bytes(sample)
    r = run(java, "-cp", str(classes), "academy.fleet.FleetAuditorTest",
            cwd=str(work))
    passes, fails = r.stdout.count("PASS "), r.stdout.count("FAIL ")
    gate("java-harness", r.returncode == 0 and fails == 0,
         f"{passes} PASS {fails} FAIL")
    print(r.stdout.strip())
    if r.returncode or fails: return None
    entries = [("META-INF/MANIFEST.MF",
                (f"Main-Class: academy.fleet.Main\n"
                 f"Implementation-Title: Fleet Audit CLI\n"
                 f"Implementation-Version: {VERSION}\n").encode(), 0o100644)]
    for name in ("AuditReport", "CsvDeviceLoader", "Device",
                 "FleetAuditor", "Main"):
        entries.append((f"academy/fleet/{name}.class",
                        (classes / f"academy/fleet/{name}.class").read_bytes(),
                        0o100644))
    entries.append(("devices.csv", sample, 0o100644))
    jar = zip_bytes(entries)
    jar_path = work / "fleet-audit.jar"; jar_path.write_bytes(jar)
    for label, args, want, needle in [
            ("jar-version", ["--version"], 0, f"Fleet Audit CLI {VERSION}"),
            ("jar-help", ["--help"], 0, "Usage:"),
            ("jar-sample", [], 0, "Devices:"),
            ("jar-bogus", ["--bogus"], 2, "unknown option --bogus"),
            ("jar-missing", ["no-such-file-xyz.csv"], 1, "no such file")]:
        r = run(java, "-jar", str(jar_path), *args, cwd=str(work))
        gate(label, r.returncode == want and needle in (r.stdout + r.stderr),
             f"exit {r.returncode}")
    return jar

def make_icns(dest):
    """icns from icon.png. macOS: sips/iconutil. Linux: PIL if present,
    else embed the 512 PNG as ic09 only."""
    icon = ROOT / "icon.png"
    if sys.platform == "darwin":
        iconset = dest.parent / "FleetAuditCLI.iconset"
        if iconset.exists(): shutil.rmtree(iconset)
        iconset.mkdir(parents=True)
        for px, suffix in [(16, ""), (32, "@2x"), (32, ""), (64, "@2x"),
                           (128, ""), (256, "@2x"), (256, ""), (512, "@2x"),
                           (512, "")]:
            base = {16: 16, 32: 16 if suffix else 32, 64: 32, 128: 128,
                    256: 128 if suffix else 256, 512: 256 if suffix else 512}[px]
            out = iconset / f"icon_{base}x{base}{suffix}.png"
            r = run("sips", "-z", str(px), str(px), str(icon), "--out", str(out))
            if r.returncode: gate("icon-sips", False, r.stderr[:200]); return
        r = run("iconutil", "-c", "icns", str(iconset), "-o", str(dest))
        gate("icon-iconutil", r.returncode == 0, r.stderr.strip()[:200])
        shutil.rmtree(iconset)
        return
    try:
        from PIL import Image
        im = Image.open(icon).convert("RGBA")
        parts = []
        for typ, px in (("icp4", 16), ("icp5", 32), ("ic11", 32),
                        ("ic12", 64), ("ic07", 128), ("ic13", 256),
                        ("ic08", 256), ("ic14", 512), ("ic09", 512)):
            b = io.BytesIO(); im.resize((px, px), Image.LANCZOS).save(b, "PNG")
            data = b.getvalue()
            parts.append(typ.encode() + (len(data) + 8).to_bytes(4, "big") + data)
        body = b"".join(parts)
        dest.write_bytes(b"icns" + (len(body) + 8).to_bytes(4, "big") + body)
    except ImportError:
        data = icon.read_bytes()
        part = b"ic09" + (len(data) + 8).to_bytes(4, "big") + data
        dest.write_bytes(b"icns" + (len(part) + 8).to_bytes(4, "big") + part)

def run_pty(argv, env_extra=None):
    """Run argv with stdout on a pty (the launcher's tty path)."""
    env = dict(os.environ); env.update(env_extra or {})
    out = []
    def read(fd):
        data = os.read(fd, 4096); out.append(data); return data
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(argv[0], argv, env)
    try:
        while True:
            try:
                data = os.read(fd, 4096)
            except OSError:
                break
            if not data: break
            out.append(data)
    finally:
        _, status = os.waitpid(pid, 0)
        os.close(fd)
    return os.waitstatus_to_exitcode(status), b"".join(out).decode(
        "utf-8", "replace").replace("\r\n", "\n")

def execution_gates(exe):
    """Execute the shipped launcher on macOS. Fails closed."""
    exe = str(exe)
    rc, out = run_pty([exe, "--version"])
    gate("exec-version", rc == 0 and out.strip() == f"Fleet Audit CLI {VERSION}",
         f"exit {rc} {out.strip()!r}")
    rc, out = run_pty([exe, "--help"])
    gate("exec-help", rc == 0 and "Usage:" in out, f"exit {rc}")
    rc, out = run_pty([exe, str(ROOT / "data/devices.csv")])
    gate("exec-sample-csv", rc == 0 and "Devices:" in out, f"exit {rc}")
    rc, out = run_pty([exe, "--bogus"])
    gate("exec-bogus-exit2", rc == 2 and "unknown option --bogus" in out,
         f"exit {rc}")
    # GUI no-args path: stdout is a pipe, dry-run prints the Terminal exec.
    env = dict(os.environ, FLEET_AUDIT_LAUNCHER_DRYRUN="1")
    r = subprocess.run([exe], capture_output=True, text=True, env=env)
    gate("exec-dryrun-gui-open",
         r.returncode == 0 and r.stdout.splitlines()[:3] ==
         ["/usr/bin/open", "-a", "Terminal"] and
         r.stdout.strip().endswith("Fleet-Audit-CLI.command"),
         f"exit {r.returncode} {r.stdout.strip()!r}")
    r = subprocess.run([exe, "/tmp/export.csv"], capture_output=True,
                       text=True, env=env)
    gate("exec-dryrun-gui-args",
         r.returncode == 0 and r.stdout.startswith("/usr/bin/osascript") and
         "do script" in r.stdout and "/tmp/export.csv" in r.stdout and
         "run-cli.sh" in r.stdout,
         f"exit {r.returncode}")
    # Sample report through the .command script's core (no press-Return).
    res = APP / "Contents/Resources"
    r = run("/bin/sh", str(res / "run-cli.sh"), str(res / "devices.csv"))
    gate("exec-sample-report", r.returncode == 0 and "Devices:" in r.stdout,
         f"exit {r.returncode} {r.stderr.strip()[:160]}")

def main():
    darwin = sys.platform == "darwin"
    java, javac = find_jdk()
    gate("jdk-found", bool(java), java or "none")
    if not java: return 1
    if DIST.exists(): shutil.rmtree(DIST)
    (APP / "Contents/MacOS").mkdir(parents=True)
    (APP / "Contents/Resources").mkdir(parents=True)
    work = DIST / "work"; work.mkdir()
    jar = build_jar(java, javac, work)
    if jar is None: return 1

    exe = APP / f"Contents/MacOS/{EXE}"
    if darwin:
        r = run("clang", "-arch", "x86_64", f"-mmacosx-version-min={MINOS}",
                "-O2", "-Wall", "-Wextra", str(ROOT / "app/launcher.c"),
                "-o", str(exe))
        gate("launcher-build-libsystem", r.returncode == 0,
             r.stderr.strip()[:300])
        if r.returncode: return 1
    else:
        exe.write_bytes(b"CI-BUILD-PLACEHOLDER: Mach-O built on macOS CI\n")
        print("NOTE linux: portable gates only; Mach-O is a CI product, "
              "execution gate runs on macOS CI")
    shutil.copy(ROOT / "app/Info.plist", APP / "Contents/Info.plist")
    res = APP / "Contents/Resources"
    (res / "fleet-audit.jar").write_bytes(jar)
    for f in ("run-cli.sh", "Fleet-Audit-CLI.command"):
        shutil.copy(ROOT / "app" / f, res / f); os.chmod(res / f, 0o755)
    shutil.copy(ROOT / "data/devices.csv", res / "devices.csv")
    shutil.copy(ROOT / "README.md", res / "README.md")
    make_icns(res / "FleetAuditCLI.icns")
    os.chmod(exe, 0o755)
    if darwin:
        r = run("codesign", "--force", "--sign", "-", str(APP))
        gate("adhoc-sign", r.returncode == 0, r.stderr.strip()[:200])
        r = run("codesign", "--verify", "--strict", str(APP))
        gate("codesign-verify", r.returncode == 0, r.stderr.strip()[:200])
        r = run("otool", "-L", str(exe))
        gate("links-libsystem", "libSystem" in r.stdout,
             r.stdout.strip().replace("\n", " | ")[:200])
        r = run("vtool", "-show-build", str(exe))
        gate("vtool-minos", f"minos {MINOS}" in r.stdout,
             r.stdout.strip().replace("\n", " | "))
        data = exe.read_bytes()
        gate("macho-magic", data[:4] == b"\xcf\xfa\xed\xfe", data[:4].hex())
        gate("macho-arch-x86_64",
             struct.unpack("<I", data[4:8])[0] == 0x01000007)
        execution_gates(exe)

    plist = plistlib.loads((APP / "Contents/Info.plist").read_bytes())
    gate("plist-name", plist.get("CFBundleName") == NAME)
    gate("plist-display-name", plist.get("CFBundleDisplayName") == NAME)
    gate("plist-executable", plist.get("CFBundleExecutable") == EXE)
    gate("plist-identifier", plist.get("CFBundleIdentifier") == BUNDLE_ID)
    gate("plist-versions-equal",
         plist.get("CFBundleVersion") == VERSION ==
         plist.get("CFBundleShortVersionString"))
    gate("plist-getinfo", NAME in plist.get("CFBundleGetInfoString", "") and
         VERSION in plist.get("CFBundleGetInfoString", ""))
    gate("plist-min-system", plist.get("LSMinimumSystemVersion") == MINOS)
    gate("plist-icon-file", plist.get("CFBundleIconFile") == "FleetAuditCLI")
    gate("plist-no-runtime-identity",
         not any(k in plist for k in ("JVMVersion", "JavaVersion",
                                      "LSEnvironment")))
    icon = (res / "FleetAuditCLI.icns").read_bytes()
    gate("icon-icns-magic", icon[:4] == b"icns" and
         struct.unpack(">I", icon[4:8])[0] == len(icon), f"{len(icon)} B")
    gate("executable-bit", os.access(exe, os.X_OK))

    # Deterministic zip, 0.2.0 layout preserved.
    entries = {}
    def add(name, data, mode=0o100644):
        parts = name.split("/")
        for i in range(1, len(parts)):
            entries.setdefault("/".join(parts[:i]) + "/", (b"", 0o40755))
        entries[name] = (data, mode)
    app_rel = f"{TOP}/{NAME}.app/Contents/"
    for p in sorted(APP.rglob("*")):
        if p.is_file():
            mode = 0o100755 if (p == exe or p.suffix in (".sh", ".command")) \
                else 0o100644
            add(app_rel + str(p.relative_to(APP / "Contents")),
                p.read_bytes(), mode)
    add(f"{TOP}/README.md", (ROOT / "README.md").read_bytes())
    add(f"{TOP}/data/devices.csv", (ROOT / "data/devices.csv").read_bytes())
    src_files = ["app/launcher.c", "app/Info.plist", "app/run-cli.sh",
                 "app/Fleet-Audit-CLI.command", "build.sh", "package.sh",
                 "tools/package.py", ".github/workflows/build.yml",
                 "LICENSE-ACADEMY.txt"]
    src_files += [str(p.relative_to(ROOT))
                  for p in sorted((ROOT / "src").rglob("*.java"))]
    for rel in src_files:
        mode = 0o100755 if rel.endswith((".sh", ".command")) else 0o100644
        add(f"{TOP}/src/{rel}", (ROOT / rel).read_bytes(), mode)
    final = [(n, entries[n][0], entries[n][1]) for n in sorted(entries)]
    blob = zip_bytes(final)
    again = zip_bytes(final)
    gate("zip-deterministic",
         hashlib.sha256(blob).digest() == hashlib.sha256(again).digest())
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        gate("zip-app-executable",
             f"{TOP}/{NAME}.app/Contents/MacOS/{EXE}" in names)
        gate("zip-source-included", f"{TOP}/src/app/launcher.c" in names)
        gate("zip-roundtrip", z.testzip() is None)
    ZIP.write_bytes(blob)
    shutil.rmtree(work)
    print(f"artifact {ZIP.name} {len(blob)} B "
          f"sha256 {hashlib.sha256(blob).hexdigest()}")
    print(f"gate: {PASS} passed, {FAIL} failed, {PASS + FAIL} total")
    return 1 if FAIL else 0

if __name__ == "__main__":
    sys.exit(main())
