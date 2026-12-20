package academy.fleet;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

/**
 * Parses device records from CSV.
 *
 * <p>Expected header:
 * {@code serial,model,osVersion,enrolled,supervised,managedLostModeReady,lastCheckIn}
 *
 * <p>Demonstrates: try-with-resources, checked-exception handling at the
 * boundary, and fail-fast parsing with line numbers in error messages.
 */
public final class CsvDeviceLoader {

    private static final int EXPECTED_COLUMNS = 7;

    private CsvDeviceLoader() {
        // Utility class: no instances.
    }

    public static List<Device> load(Reader source) throws IOException {
        List<Device> devices = new ArrayList<>();
        try (BufferedReader reader = new BufferedReader(source)) {
            String header = reader.readLine();
            if (header == null) {
                return devices;
            }
            String line;
            int lineNumber = 1;
            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue;
                }
                devices.add(parseLine(line, lineNumber));
            }
        }
        return devices;
    }

    private static Device parseLine(String line, int lineNumber) {
        String[] f = line.split(",", -1);
        if (f.length != EXPECTED_COLUMNS) {
            throw new IllegalArgumentException(
                    "line " + lineNumber + ": expected " + EXPECTED_COLUMNS
                            + " columns, got " + f.length);
        }
        try {
            return new Device(
                    f[0].trim(),
                    f[1].trim(),
                    f[2].trim(),
                    Boolean.parseBoolean(f[3].trim()),
                    Boolean.parseBoolean(f[4].trim()),
                    Boolean.parseBoolean(f[5].trim()),
                    LocalDate.parse(f[6].trim()));
        } catch (RuntimeException e) {
            throw new IllegalArgumentException(
                    "line " + lineNumber + ": " + e.getMessage(), e);
        }
    }
}
