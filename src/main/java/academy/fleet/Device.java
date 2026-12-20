package academy.fleet;

import java.time.LocalDate;
import java.util.Objects;

/**
 * One managed device as exported from an MDM (Jamf, Intune, Apple School Manager).
 *
 * <p>A {@code record} gives us an immutable value type with generated
 * constructor, accessors, {@code equals}/{@code hashCode}/{@code toString}.
 * The compact constructor validates invariants at construction time, so an
 * invalid Device can never exist in the program.
 */
public record Device(
        String serial,
        String model,
        String osVersion,
        boolean enrolled,
        boolean supervised,
        boolean managedLostModeReady,
        LocalDate lastCheckIn) {

    public Device {
        Objects.requireNonNull(serial, "serial");
        Objects.requireNonNull(model, "model");
        Objects.requireNonNull(osVersion, "osVersion");
        Objects.requireNonNull(lastCheckIn, "lastCheckIn");
        if (serial.isBlank()) {
            throw new IllegalArgumentException("serial must not be blank");
        }
    }

    /** Major OS version, e.g. "17" from "17.4.1". Used for OS-spread grouping. */
    public String osMajor() {
        int dot = osVersion.indexOf('.');
        return dot < 0 ? osVersion : osVersion.substring(0, dot);
    }
}
