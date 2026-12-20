package academy.fleet;

import java.util.Comparator;
import java.util.List;
import java.util.Map;

/**
 * Renders a {@link FleetAuditor} as a plain-text report.
 *
 * <p>Demonstrates: {@code StringBuilder}, formatted output, and sorting
 * map entries with a composed comparator (count descending, name ascending
 * as the tiebreak so output is deterministic).
 */
public final class AuditReport {

    private AuditReport() {
        // Utility class: no instances.
    }

    public static String render(FleetAuditor auditor) {
        StringBuilder out = new StringBuilder();
        out.append("Fleet Audit — read-only inventory\n");
        out.append("================================\n");
        out.append(String.format("Devices:        %d%n", auditor.total()));
        out.append(String.format("Enrolled:       %d (%.1f%%)%n",
                auditor.enrolledCount(),
                FleetAuditor.percent(auditor.enrolledCount(), auditor.total())));
        out.append(String.format("Supervised:     %d (%.1f%%)%n",
                auditor.supervisedCount(),
                FleetAuditor.percent(auditor.supervisedCount(), auditor.total())));

        out.append("\nOS spread (major version):\n");
        appendSpread(out, auditor.osSpread());

        out.append("\nModel spread:\n");
        appendSpread(out, auditor.modelSpread());

        List<Device> gaps = auditor.lostModeGaps();
        out.append(String.format("%nManaged Lost Mode gaps (supervised, not ready): %d%n", gaps.size()));
        gaps.forEach(d -> out.append(String.format("  %s  %s  OS %s%n",
                d.serial(), d.model(), d.osVersion())));

        List<Device> stale = auditor.staleDevices();
        out.append(String.format("%nStale check-ins (>%d days): %d%n",
                FleetAuditor.STALE_AFTER_DAYS, stale.size()));
        stale.forEach(d -> out.append(String.format("  %s  last seen %s%n",
                d.serial(), d.lastCheckIn())));

        return out.toString();
    }

    private static void appendSpread(StringBuilder out, Map<String, Long> spread) {
        spread.entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue(Comparator.reverseOrder())
                        .thenComparing(Map.Entry.comparingByKey()))
                .forEach(e -> out.append(String.format("  %-24s %d%n", e.getKey(), e.getValue())));
    }
}
