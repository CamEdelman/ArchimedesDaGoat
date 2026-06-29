import pyvisa
import time
import csv
import os
from datetime import datetime

inst = None

# ---- SETTINGS ----
METER_CH = "121"   # ✅ Updated measurement channel


# -------------------------------------------------------------
# GET SAFE SAVE PATH
# -------------------------------------------------------------
def get_save_path():
    onedrive = os.path.join(os.path.expanduser("~"), "OneDrive - Landis+Gyr", "Desktop")
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    fallback = os.path.join(os.getcwd(), "DAQ_Logs")

    if os.path.exists(onedrive):
        return onedrive
    elif os.path.exists(desktop):
        return desktop
    else:
        os.makedirs(fallback, exist_ok=True)
        return fallback


# -------------------------------------------------------------
# CONNECT
# -------------------------------------------------------------
def connect_instrument():
    global inst

    rm = pyvisa.ResourceManager()
    resources = rm.list_resources()

    if not resources:
        print("No VISA resources found.")
        return False

    print("\nAvailable Resources:")
    for i, r in enumerate(resources):
        print(f"{i}: {r}")

    try:
        selection = int(input("\nSelect instrument index: "))
        inst = rm.open_resource(resources[selection])
        inst.timeout = 5000

        print("Connected successfully.\n")

        # Disable beep
        inst.write("SYST:BEEP:STAT OFF")

        return True

    except Exception as e:
        print(f"Connection failed: {e}")
        return False


# -------------------------------------------------------------
# MEASURE CURRENT (robust with retry)
# -------------------------------------------------------------
def measure_current(inst, ch):
    for _ in range(3):  # retry up to 3 times
        try:
            raw = inst.query(f"MEAS:CURR:DC? AUTO,DEF,(@{ch})").strip()
            amps = float(raw)
            return amps, amps * 1000
        except:
            time.sleep(0.2)
    return None, None


# -------------------------------------------------------------
# READ ERRORS
# -------------------------------------------------------------
def read_all_errors(inst):
    errors = []
    try:
        while True:
            err = inst.query("SYST:ERR?").strip()
            if err.startswith("+0"):
                break
            errors.append(err)
    except:
        pass
    return errors


# -------------------------------------------------------------
# MAIN LOOP
# -------------------------------------------------------------
def run_test():
    global inst

    base_path = get_save_path()

    filename = os.path.join(
        base_path,
        f"switch_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    )

    print(f"\nSaving CSV to:\n{filename}\n")

    csvfile = open(filename, "w", newline="")
    writer = csv.writer(csvfile)

    writer.writerow([
        "Timestamp",
        "State",
        "Current (A)",
        "Current (mA)",
        "Errors"
    ])

    print("Running test (CTRL + C to stop)\n")

    try:
        while True:
            # ---------- OPEN ----------
            print("Opening Ch201")
            inst.write("ROUT:OPEN (@201)")
            time.sleep(0.3)

            amps, milliamps = measure_current(inst, METER_CH)
            errors = read_all_errors(inst)

            # Filter transient +305 errors
            errors = [e for e in errors if "+305" not in e]

            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            print(f"{ts} | OPEN  | {milliamps:.6f} mA | Errors: {errors}")

            writer.writerow([
                ts,
                "OPEN",
                amps,
                milliamps,
                "; ".join(errors) if errors else "0"
            ])
            csvfile.flush()

            time.sleep(5)

            # ---------- CLOSE ----------
            print("Closing Ch201")
            inst.write("ROUT:CLOSE (@201)")
            time.sleep(0.6)  # extra settle time for CLOSE

            amps, milliamps = measure_current(inst, METER_CH)
            errors = read_all_errors(inst)

            # Filter transient +305 errors
            errors = [e for e in errors if "+305" not in e]

            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            print(f"{ts} | CLOSE | {milliamps:.6f} mA | Errors: {errors}")

            writer.writerow([
                ts,
                "CLOSE",
                amps,
                milliamps,
                "; ".join(errors) if errors else "0"
            ])
            csvfile.flush()

            time.sleep(5)

    except KeyboardInterrupt:
        print("\nTest stopped by user.")

    finally:
        csvfile.close()
        print(f"\n✅ Log saved to:\n{filename}")


# -------------------------------------------------------------
# MAIN
# -------------------------------------------------------------
def main():
    if connect_instrument():
        run_test()

    if inst:
        inst.close()


if __name__ == "__main__":
    main()