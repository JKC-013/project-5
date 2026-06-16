import json
from pymongo import MongoClient
from bson import ObjectId
from tqdm import tqdm


# Custom encoder to handle MongoDB's ObjectId translation seamlessly
class MongoEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, ObjectId):
            return str(obj)
        return super().default(obj)


def export_mongodb_data():
    # 1. Connect to MongoDB
    client = MongoClient("mongodb://localhost:27017/")
    db = client["countly"]
    collection = db["summary"]

    # 2. Get total count for the progress bar calculation
    print("Counting documents in collection... (this might take a moment)")
    total_docs = collection.estimated_document_count()
    print(f"Found {total_docs:,} documents to export.")

    output_filename = "mongodb_large_export.json"

    # 3. Stream data and write to file to prevent RAM exhaustion
    print("\nStarting Export:")
    with open(output_filename, "w", encoding="utf-8") as json_file:
        # Start the JSON array structure
        json_file.write("[\n")

        # Initialize the progress bar
        # 'unit' tracks documents, 'leave=True' keeps the finished bar visible
        cursor = collection.find()

        for i, doc in enumerate(tqdm(cursor, total=total_docs, desc="Exporting Data", unit="doc")):
            # Convert the document to a JSON string using our custom encoder
            json_str = json.dumps(doc, cls=MongoEncoder, ensure_ascii=False)

            # If it's not the first document, prepend a comma to maintain valid JSON format
            if i > 0:
                json_file.write(",\n")

            json_file.write("    " + json_str)

        # Close the JSON array structure
        json_file.write("\n]")

    print(f"\n Export complete! Data successfully saved to {output_filename}")


if __name__ == "__main__":
    export_mongodb_data()