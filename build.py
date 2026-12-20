#!/usr/bin/env python3
"""Fleet Audit CLI 0.2.0 staged build (no publish).

Compiles the Java CLI (--release 17), runs the harness and CLI smoke
checks, cross-compiles the native Mach-O launcher (x86_64, minos
10.15, ad-hoc signed, no libSystem), builds the .icns from the
catalogue icon, assembles Fleet Audit CLI.app in a deterministic
zip, and writes the catalogue copy draft with the real size/sha256.
"""
import hashlib, io, json, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
JDK = HOME / "workspace/tools/jdk-21.0.13.1+2/bin"
JAVA, JAVAC = str(JDK / "java"), str(JDK / "javac")
PORTFOLIO = HOME / ("workspace/goals/java-fluency-and-updated-resume-by-monday"
                    "/files/java-portfolio")
ICON = HOME / ("workspace/goals/java-fluency-and-updated-resume-by-monday"
               "/hidden_files/fleet-audit-cli-publish-0153/fleet-audit-cli.png")
VERSION = "0.2.0"
DATE = (2026, 12, 20, 0, 0, 0)
TMP = Path("/tmp/fleet-audit-cli-0.2.0-build")

def sha(b): return hashlib.sha256(b).hexdigest()
def die(m): print("FAIL:", m); sys.exit(1)
def run(args, **kw):
    r = subprocess.run(args, capture_output=True, text=True, **kw)
    return r

def zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name, DATE)
            info.create_system = 3
            info.external_attr = (mode & 0xFFFF) << 16
            info.compress_type = (zipfile.ZIP_STORED if name.endswith("/")
                                  else zipfile.ZIP_DEFLATED)
            z.writestr(info, data)
    return buf.getvalue()

def main():
    TMP.mkdir(parents=True, exist_ok=True)
    srcs = sorted((HERE / "src/java/academy/fleet").glob("*.java"))
    main_src = (HERE / "src/java/academy/fleet/Main.java").read_text()
    if 'VERSION = "0.2.0"' not in main_src:
        die("Main VERSION gate")
    classes_dir = TMP / "classes"
    subprocess.run(["rm", "-rf", str(classes_dir)])
    classes_dir.mkdir(parents=True)
    r = run([JAVAC, "-encoding", "UTF-8", "--release", "17",
             "-d", str(classes_dir)] + [str(s) for s in srcs])
    if r.returncode != 0:
        die("javac: " + r.stderr)
    print("compile: OK", len(srcs), "sources")

    sample = (PORTFOLIO / "data/devices.csv").read_bytes()
    (classes_dir / "devices.csv").write_bytes(sample)

    r = run([JAVA, "-cp", str(classes_dir),
             "academy.fleet.FleetAuditorTest"], cwd=TMP)
    passes = r.stdout.count("PASS ")
    fails = r.stdout.count("FAIL ")
    print(f"harness: {passes} PASS, {fails} FAIL, exit {r.returncode}")
    if r.returncode != 0 or fails:
        die("harness\n" + r.stdout + r.stderr)

    jar_entries = [("META-INF/MANIFEST.MF",
                    b"Main-Class: academy.fleet.Main\n"
                    b"Implementation-Title: Fleet Audit CLI\n"
                    b"Implementation-Version: 0.2.0\n", 0o100644)]
    for name in ("AuditReport", "CsvDeviceLoader", "Device",
                 "FleetAuditor", "Main"):
        jar_entries.append((f"academy/fleet/{name}.class",
                            (classes_dir / f"academy/fleet/{name}.class").read_bytes(),
                            0o100644))
    jar_entries.append(("devices.csv", sample, 0o100644))
    jar = zip_bytes(jar_entries)
    (TMP / "fleet-audit.jar").write_bytes(jar)
    print(f"jar: {len(jar)} B sha256 {sha(jar)}")

    smoke = []
    def check(label, args, want_exit, needle=None, cwd=None):
        r = run([JAVA, "-jar", str(TMP / "fleet-audit.jar")] + args,
                cwd=cwd or TMP)
        ok = r.returncode == want_exit and (needle is None or
             needle in (r.stdout + r.stderr))
        smoke.append((label, ok))
        print(f"smoke {label}: exit {r.returncode} {'OK' if ok else 'FAIL'}")
        if not ok:
            die(f"smoke {label}: {r.stdout} {r.stderr}")
    check("--version", ["--version"], 0, "Fleet Audit CLI 0.2.0")
    check("--help", ["--help"], 0, "Usage:")
    check("sample-default", [], 0, "Devices:")
    (TMP / "own.csv").write_bytes(sample)
    check("csv-arg", [str(TMP / "own.csv")], 0, "Devices:")
    check("--bogus", ["--bogus"], 2, "unknown option --bogus")
    check("missing-file", ["no-such-file-xyz.csv"], 1, "no such file")
    print(f"smoke: {sum(1 for _, ok in smoke if ok)}/{len(smoke)}")

    # Native launcher: clang -> Mach-O object, ld64.lld -> executable.
    obj = TMP / "launcher.o"
    r = run(["clang", "-target", "x86_64-apple-darwin19", "-O2",
             "-fno-stack-protector", "-fno-builtin", "-c", str(HERE / "src/launcher.c"),
             "-o", str(obj)])
    if r.returncode != 0:
        die("clang: " + r.stderr)
    exe = TMP / "Fleet Audit CLI"
    r = run(["/usr/lib/llvm-23/bin/ld64.lld", "-arch", "x86_64",
             "-platform_version", "macos", "10.15", "10.15",
             "-e", "_main", "-adhoc_codesign", "-no_uuid",
             "-o", str(exe), str(obj)])
    if r.returncode != 0:
        die("ld64.lld: " + r.stderr)
    launcher = exe.read_bytes()
    print(f"launcher: {len(launcher)} B sha256 {sha(launcher)} "
          f"magic {launcher[:4].hex()}")

    # .icns from the 512px catalogue icon.
    from PIL import Image
    icon = Image.open(ICON).convert("RGBA")
    if icon.size != (512, 512):
        die(f"icon size {icon.size}")
    icns_parts = []
    for typ, px in (("icp4", 16), ("icp5", 32), ("ic11", 32),
                    ("ic12", 64), ("ic07", 128), ("ic13", 256),
                    ("ic08", 256), ("ic14", 512), ("ic09", 512)):
        b = io.BytesIO()
        icon.resize((px, px), Image.LANCZOS).save(b, "PNG")
        data = b.getvalue()
        icns_parts.append(typ.encode() + (len(data) + 8).to_bytes(4, "big") + data)
    body = b"".join(icns_parts)
    icns = b"icns" + (len(body) + 8).to_bytes(4, "big") + body
    print(f"icns: {len(icns)} B sha256 {sha(icns)}")

    readme = (HERE / "src/README.md").read_bytes()
    top = f"Fleet-Audit-CLI-{VERSION}/"
    app = top + "Fleet Audit CLI.app/Contents/"
    entries = {}
    def add(name, data, mode=0o100644):
        parts = name.split("/")
        for i in range(1, len(parts)):
            entries.setdefault("/".join(parts[:i]) + "/", (b"", 0o40755))
        entries[name] = (data, mode)
    add(app + "Info.plist", (HERE / "src/Info.plist").read_bytes())
    add(app + "MacOS/Fleet Audit CLI", launcher, 0o100755)
    add(app + "Resources/fleet-audit.jar", jar)
    add(app + "Resources/run-cli.sh",
        (HERE / "src/run-cli.sh").read_bytes(), 0o100755)
    add(app + "Resources/Fleet-Audit-CLI.command",
        (HERE / "src/Fleet-Audit-CLI.command").read_bytes(), 0o100755)
    add(app + "Resources/devices.csv", sample)
    add(app + "Resources/FleetAuditCLI.icns", icns)
    add(app + "Resources/README.md", readme)
    add(top + "README.md", readme)
    add(top + "data/devices.csv", sample)
    for p in sorted((HERE / "src").rglob("*")):
        if p.is_file():
            mode = 0o100755 if p.suffix in (".sh", ".command") else 0o100644
            add(top + "src/" + str(p.relative_to(HERE / "src")),
                p.read_bytes(), mode)
    final = [(n, entries[n][0], entries[n][1]) for n in sorted(entries)]
    zbuf = zip_bytes(final)
    rt = zipfile.ZipFile(io.BytesIO(zbuf))
    if rt.testzip() is not None or len(rt.infolist()) != len(final):
        die("zip round-trip")
    for name, data, _ in final:
        if not name.endswith("/") and sha(rt.read(name)) != sha(data):
            die("zip round-trip " + name)
    out = HERE / f"Fleet-Audit-CLI-{VERSION}.zip"
    out.write_bytes(zbuf)
    print(f"zip: {len(zbuf)} B sha256 {sha(zbuf)} entries {len(final)} "
          f"round-trip OK -> {out}")

    draft = {
        "id": "fleet-audit-cli",
        "name": "Fleet Audit CLI",
        "bundleId": "com.detroitautomationacademy.fleet-audit-cli",
        "category": "Utilities",
        "version": VERSION,
        "status": "testing",
        "minMacOS": "10.15",
        "license": "Academy License (revocable)",
        "sizeBytes": len(zbuf),
        "sha256": sha(zbuf),
        "downloadURL": ("https://github.com/AutomatedTechnologies/"
                        "fleet-audit-cli/releases/download/v0.2.0/"
                        "Fleet-Audit-CLI-0.2.0.zip"),
        "sourceURL": "https://github.com/AutomatedTechnologies/fleet-audit-cli",
        "iconURL": "https://detroitautomationacademy.com/store/icons/fleet-audit-cli.png",
        "tagline": ("Read-only device-fleet inventory report from a CSV "
                    "export — enrollment, supervision, Lost Mode gaps, "
                    "stale check-ins."),
        "description": (
            "Fleet Audit CLI 0.2.0 is the Detroit Automation Academy's "
            "command-line fleet inventory tool, written in Java, now "
            "shipped as a real macOS app: Fleet Audit CLI.app (native "
            "launcher, macOS 10.15+). Launching it opens Terminal and "
            "runs the report on the bundled sample fleet (8 devices); "
            "pass your own CSV export from a terminal for your fleet. "
            "It reads a device CSV export "
            "(serial,model,osVersion,enrolled,supervised,"
            "managedLostModeReady,lastCheckIn) and prints a read-only "
            "report: device count, enrolled and supervised "
            "percentages, OS and model spread, supervised devices "
            "that cannot enter Managed Lost Mode, and stale check-ins "
            "older than 30 days. Nothing in the tenant is changed; "
            "the tool only reads. Requires Java 17 or newer, not "
            "bundled in this app (Eclipse Temurin 17.0.8.1+1 "
            "rig-verified, macOS 10.15+; the app also finds "
            "JavaDistro's bundled runtime, and prints a plain error "
            "in Terminal if no Java 17+ is present). Unsigned "
            "(ad-hoc signed launcher), status testing. Academy "
            "License (revocable); source included in the download."),
        "buildNotes": (
            "Fleet Audit CLI 0.2.0 — identity re-deploy under the "
            "2026-12-20 app-publishing SOP. 0.1.0 shipped no .app at "
            "all (zip of jar + shell launcher), so JavaDistro Launch "
            "opened the extracted folder and the CLI never ran. 0.2.0 "
            "ships Fleet Audit CLI.app: CFBundleName/DisplayName "
            "Fleet Audit CLI, CFBundleVersion and "
            "CFBundleShortVersionString both 0.2.0, bundleId "
            "com.detroitautomationacademy.fleet-audit-cli (now set "
            "in the catalogue), native x86_64 Mach-O launcher "
            "(minos 10.15, ad-hoc signed, no libSystem) that runs "
            "the CLI in Terminal — sample fleet on GUI launch, exact "
            "arguments from a shell. Java 17+ required and not "
            "bundled: bundling the Temurin runtime costs about "
            "30.2 MB compressed (measured from JavaDistro 1.2.1) "
            "against this download's size; the launcher checks the "
            "found Java's major version and errors plainly in "
            "Terminal if absent or older than 17. CLI behaviour "
            "preserved from 0.1.0; harness and smoke counts in the "
            "staged build report. Rig gate: install to "
            "/Applications/Fleet Audit CLI.app, Get Info reads "
            "0.2.0, Launch opens Terminal with the sample report, "
            "Open Installed Location reveals Fleet Audit CLI.app "
            "selected."),
        "audit": {"complete": False, "disassembled": False,
                  "recompiled": False, "scanned": False},
        "datePublished": "2026-12-20",
    }
    (HERE / "catalogue-draft.json").write_text(
        json.dumps(draft, indent=1, ensure_ascii=False) + "\n")
    print("catalogue-draft.json written (draft only, not published)")
    print(f"RESULT size={len(zbuf)} sha256={sha(zbuf)} "
          f"harness={passes} smoke={len(smoke)}")

if __name__ == "__main__":
    main()
