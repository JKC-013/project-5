import json


def run_filtering():
    json_filename = "mongodb_large_export.json"
    output_filename = "filtered_product_ids.json"

    print(f"Step 1: Reading massive JSON file: {json_filename}...")
    unique_product_ids = set()

    # Memory-safe line-by-line parsing
    with open(json_filename, "r", encoding="utf-8") as f:
        for line in f:
            clean_line = line.strip().rstrip(",")
            if clean_line.startswith("{") and clean_line.endswith("}"):
                try:
                    doc = json.loads(clean_line)

                    # FILTER 1: Must belong to 'view_product_detail'
                    if doc.get("collection") == "view_product_detail":
                        prod_id = doc.get("product_id")

                        # FILTER 2: Must be a valid, non-false string
                        if prod_id and prod_id != "false":
                            unique_product_ids.add(str(prod_id).strip())
                except json.JSONDecodeError:
                    continue

    # Convert set to a list so it can be saved as standard JSON array
    id_list = list(unique_product_ids)
    print(f"--> Double-filtering complete. Found {len(id_list):,} unique product IDs.")

    # Save the isolated unique IDs out to a small configuration reference file
    print(f"Saving filtered IDs to: {output_filename}...")
    with open(output_filename, "w", encoding="utf-8") as out_file:
        json.dump(id_list, out_file, indent=4)

    print("Filtering complete! You are now ready to run run_crawl.py.")


if __name__ == "__main__":
    run_filtering()