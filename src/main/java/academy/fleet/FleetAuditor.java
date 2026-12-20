package academy.fleet;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Read-only analysis of a device fleet: the same questions a Fleet Audit
 * answers in its first pass. Nothing here mutates the fleet.
 *
 * <p>Demonstrates: streams, collectors ({@code groupingBy}, {@code counting}),
 * method references, and {@code Comparator} composition.
 */
public final class FleetAuditor {

    /** A device silent longer than this is flagged stale. */
    public static final long STALE_AFTER_DAYS = 30;

    private final List<Device> devices;
    private final LocalDate today;

    public FleetAuditor(List<Device> devices, LocalDate today) {
        this.devices = List.copyOf(devices);
        this.today = today;
    }

    public int total() {
        return devices.size();
    }

    public long enrolledCount() {
        return devices.stream().filter(Device::enrolled).count();
    }

    public long supervisedCount() {
        return devices.stream().filter(Device::supervised).count();
    }

    /** Supervised devices that cannot enter Managed Lost Mode: a recovery risk. */
    public List<Device> lostModeGaps() {
        return devices.stream()
                .filter(Device::supervised)
                .filter(d -> !d.managedLostModeReady())
                .sorted(Comparator.comparing(Device::serial))
                .toList();
    }

    /** Devices not checked in within {@link #STALE_AFTER_DAYS} days, oldest first. */
    public List<Device> staleDevices() {
        return devices.stream()
                .filter(d -> ChronoUnit.DAYS.between(d.lastCheckIn(), today) > STALE_AFTER_DAYS)
                .sorted(Comparator.comparing(Device::lastCheckIn))
                .toList();
    }

    /** Count of devices per major OS version, e.g. {"16": 4, "17": 9}. */
    public Map<String, Long> osSpread() {
        return devices.stream()
                .collect(Collectors.groupingBy(Device::osMajor, Collectors.counting()));
    }

    /** Count of devices per model. */
    public Map<String, Long> modelSpread() {
        return devices.stream()
                .collect(Collectors.groupingBy(Device::model, Collectors.counting()));
    }

    /** Percentage helper that is safe on an empty fleet. */
    public static double percent(long part, long whole) {
        return whole == 0 ? 0.0 : (100.0 * part) / whole;
    }
}
