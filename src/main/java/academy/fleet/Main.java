package academy.fleet;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;

/**
 * Fleet Audit CLI entry point.
 *
 * <pre>
 *   fleet-audit [--help] [--version] [devices.csv]
 * </pre>
 *
 * With no argument it audits {@code data/devices.csv} when present,
 * otherwise the sample fleet bundled in the jar. Exit codes: 0 success,
 * 1 unreadable or malformed input, 2 usage error. User errors print one
 * clean line to stderr — never a stack trace.
 */
public final class Main {

    public static final String VERSION = "0.2.1";

    private Main() {
        // Entry point only.
    }

    public static void main(String[] args) throws Exception {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        System.setErr(new PrintStream(System.err, true, StandardCharsets.UTF_8));
        System.exit(run(args, System.out, System.err));
    }

    /** Testable core: returns the exit code instead of calling System.exit. */
    public static int run(String[] args, PrintStream out, PrintStream err) {
        if (args.length == 1 && (args[0].equals("--help") || args[0].equals("-h"))) {
            out.print(usage());
            return 0;
        }
        if (args.length == 1 && args[0].equals("--version")) {
            out.println("Fleet Audit CLI " + VERSION);
            return 0;
        }
        if (args.length > 1) {
            err.println("fleet-audit: expected at most one argument, got " + args.length);
            err.print(usage());
            return 2;
        }
        if (args.length == 1 && args[0].startsWith("-")) {
            err.println("fleet-audit: unknown option " + args[0]);
            err.print(usage());
            return 2;
        }
        try {
            List<Device> devices = load(args.length == 1 ? Path.of(args[0]) : null);
            FleetAuditor auditor = new FleetAuditor(devices, LocalDate.now());
            out.print(AuditReport.render(auditor));
            return 0;
        } catch (NoSuchFileException e) {
            err.println("fleet-audit: no such file: " + e.getFile());
            return 1;
        } catch (IOException | IllegalArgumentException e) {
            String message = e.getMessage();
            err.println("fleet-audit: " + (message == null || message.isBlank()
                    ? e.getClass().getSimpleName() : message));
            return 1;
        }
    }

    private static List<Device> load(Path input) throws IOException {
        if (input != null) {
            try (Reader reader = Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
                return CsvDeviceLoader.load(reader);
            }
        }
        Path local = Path.of("data/devices.csv");
        if (Files.isRegularFile(local)) {
            try (Reader reader = Files.newBufferedReader(local, StandardCharsets.UTF_8)) {
                return CsvDeviceLoader.load(reader);
            }
        }
        try (InputStream sample = Main.class.getResourceAsStream("/devices.csv")) {
            if (sample == null) {
                throw new NoSuchFileException("data/devices.csv");
            }
            return CsvDeviceLoader.load(
                    new InputStreamReader(sample, StandardCharsets.UTF_8));
        }
    }

    static String usage() {
        return "Fleet Audit CLI " + VERSION + " — read-only device-fleet inventory report\n"
                + "\n"
                + "Usage:\n"
                + "  fleet-audit [devices.csv]   audit a CSV export (default: data/devices.csv,\n"
                + "                              else the sample fleet bundled in the jar)\n"
                + "  fleet-audit --help          show this help\n"
                + "  fleet-audit --version       show the version\n"
                + "\n"
                + "CSV header:\n"
                + "  serial,model,osVersion,enrolled,supervised,managedLostModeReady,lastCheckIn\n"
                + "\n"
                + "Exit codes: 0 success, 1 unreadable/malformed input, 2 usage error.\n"
                + "Requires Java 17 or newer. Nothing is changed; the tool only reads.\n";
    }
}
