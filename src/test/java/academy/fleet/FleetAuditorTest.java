package academy.fleet;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.StringReader;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;

/**
 * Self-contained test harness: no test framework required, so the portfolio
 * verifies with a bare JDK. Each check prints PASS/FAIL; the process exits
 * non-zero if anything fails, so {@code build.sh} fails closed.
 *
 * <p>Iteration 2 migrates these to JUnit 5 under Maven; the assertions carry
 * over unchanged.
 */
public final class FleetAuditorTest {

    private static int failures = 0;

    private FleetAuditorTest() {
    }

    public static void main(String[] args) throws IOException {
        LocalDate today = LocalDate.of(2026, 12, 18);
        List<Device> fleet = List.of(
                new Device("C02AAA", "iPad Air", "17.4.1", true, true, true, today.minusDays(2)),
                new Device("C02BBB", "iPad Air", "17.2", true, true, false, today.minusDays(5)),
                new Device("C02CCC", "MacBook Air", "14.5", true, false, false, today.minusDays(45)),
                new Device("C02DDD", "iPad 10th gen", "16.7.2", false, false, false, today.minusDays(90)));

        FleetAuditor auditor = new FleetAuditor(fleet, today);

        check("total", auditor.total() == 4);
        check("enrolled", auditor.enrolledCount() == 3);
        check("supervised", auditor.supervisedCount() == 2);
        check("lost-mode gaps", auditor.lostModeGaps().size() == 1
                && auditor.lostModeGaps().get(0).serial().equals("C02BBB"));
        check("stale oldest first", auditor.staleDevices().size() == 2
                && auditor.staleDevices().get(0).serial().equals("C02DDD"));
        check("os spread", auditor.osSpread().equals(Map.of("17", 2L, "14", 1L, "16", 1L)));
        check("percent empty fleet", FleetAuditor.percent(0, 0) == 0.0);
        check("osMajor", fleet.get(0).osMajor().equals("17"));

        // CSV round-trip through the loader.
        String csv = "serial,model,osVersion,enrolled,supervised,managedLostModeReady,lastCheckIn\n"
                + "C02AAA,iPad Air,17.4.1,true,true,true,2026-12-16\n";
        List<Device> loaded = CsvDeviceLoader.load(new StringReader(csv));
        check("csv load", loaded.size() == 1 && loaded.get(0).serial().equals("C02AAA"));

        // Malformed input fails fast with the line number.
        boolean threw = false;
        try {
            CsvDeviceLoader.load(new StringReader("h\nonly,three,columns\n"));
        } catch (IllegalArgumentException e) {
            threw = e.getMessage().contains("line 2");
        }
        check("csv malformed line reported", threw);

        // Report renders without error and names the gap.
        String report = AuditReport.render(auditor);
        check("report content", report.contains("Devices:        4") && report.contains("C02BBB"));

        // CLI surface: help, version, usage and input errors, exit codes.
        ByteArrayOutputStream outBuf = new ByteArrayOutputStream();
        ByteArrayOutputStream errBuf = new ByteArrayOutputStream();
        PrintStream out = new PrintStream(outBuf, true, StandardCharsets.UTF_8);
        PrintStream err = new PrintStream(errBuf, true, StandardCharsets.UTF_8);

        int helpExit = Main.run(new String[] {"--help"}, out, err);
        check("cli help exit 0", helpExit == 0
                && outBuf.toString(StandardCharsets.UTF_8).contains("Usage:"));
        outBuf.reset();
        int versionExit = Main.run(new String[] {"--version"}, out, err);
        check("cli version exit 0", versionExit == 0
                && outBuf.toString(StandardCharsets.UTF_8).trim()
                        .equals("Fleet Audit CLI " + Main.VERSION));
        check("cli version is 0.2.0", Main.VERSION.equals("0.2.0"));
        int unknownExit = Main.run(new String[] {"--bogus"}, out, err);
        check("cli unknown option exit 2", unknownExit == 2
                && errBuf.toString(StandardCharsets.UTF_8).contains("unknown option --bogus"));
        errBuf.reset();
        int tooManyExit = Main.run(new String[] {"a.csv", "b.csv"}, out, err);
        check("cli too many args exit 2", tooManyExit == 2);
        errBuf.reset();
        int missingExit = Main.run(new String[] {"no-such-file-xyz.csv"}, out, err);
        check("cli missing file exit 1 clean", missingExit == 1
                && errBuf.toString(StandardCharsets.UTF_8).contains("no such file")
                && !errBuf.toString(StandardCharsets.UTF_8).contains("Exception"));
        Path bad = Files.createTempFile("fleet-audit-bad", ".csv");
        Files.writeString(bad, "h\nonly,three,columns\n", StandardCharsets.UTF_8);
        errBuf.reset();
        int badExit = Main.run(new String[] {bad.toString()}, out, err);
        check("cli malformed csv exit 1 line named", badExit == 1
                && errBuf.toString(StandardCharsets.UTF_8).contains("line 2"));
        Files.deleteIfExists(bad);
        outBuf.reset();
        Path good = Files.createTempFile("fleet-audit-good", ".csv");
        Files.writeString(good, csv, StandardCharsets.UTF_8);
        int goodExit = Main.run(new String[] {good.toString()}, out, err);
        check("cli csv path exit 0 report", goodExit == 0
                && outBuf.toString(StandardCharsets.UTF_8).contains("Devices:        1"));
        Files.deleteIfExists(good);

        if (failures > 0) {
            System.out.println(failures + " test(s) FAILED");
            System.exit(1);
        }
        System.out.println("All tests passed.");
    }

    private static void check(String name, boolean condition) {
        System.out.println((condition ? "PASS " : "FAIL ") + name);
        if (!condition) {
            failures++;
        }
    }
}
