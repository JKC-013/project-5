import json
import csv
import IP2Location
from tqdm import tqdm


def process_ip_task_final():
    json_filename = "mongodb_large_export.json"
    csv_filename = "ip_locations.csv"

    # Path to your downloaded IP2Location BIN file
    bin_file_path = "IP2LOCATION-LITE-DB5.BIN/IP2LOCATION-LITE-DB5.BIN"

    print("Step 1: Initializing IP2Location offline database...")
    ip_database = IP2Location.IP2Location(bin_file_path)

    print("Step 2: Gathering all unique IP addresses from JSON file...")
    unique_ips = set()

    # Read line-by-line to preserve system memory (RAM)
    with open(json_filename, "r", encoding="utf-8") as f:
        for line in f:
            clean_line = line.strip().rstrip(",")
            if clean_line.startswith("{") and clean_line.endswith("}"):
                try:
                    doc = json.loads(clean_line)
                    ip = doc.get("ip")

                    # Ensure it is a valid IPv4 string format before saving
                    if ip and isinstance(ip, str) and len(ip.split('.')) == 4:
                        unique_ips.add(ip)
                except json.JSONDecodeError:
                    continue

    print(f"--> Found {len(unique_ips):,} unique IP addresses.")
    print("Step 3: Exporting IP country data directly to CSV...")

    # Matching the requested layout from your instruction document exactly
    fields = ["ip", "country"]

    with open(csv_filename, mode="w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields)
        writer.writeheader()

        # Fast local looping
        for ip in tqdm(unique_ips, desc="Processing Locations", unit="ip"):
            try:
                rec = ip_database.get_all(ip)

                writer.writerow({
                    "ip": ip,
                    "country": rec.country_long  # Generates the full country name (e.g., 'France')
                })
            except Exception as e:
                writer.writerow({
                    "ip": ip,
                    "country": f"Error: {str(e)}"
                })

    # Close the file stream connection safely
    ip_database.close()
    print(f"\nTask Complete! Successfully exported data to: {csv_filename}")


if __name__ == "__main__":
    process_ip_task_final()