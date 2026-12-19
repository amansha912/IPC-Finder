import os
import re
import csv
import logging
from datetime import datetime
from pymongo import MongoClient, UpdateOne
from dotenv import load_dotenv

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
if not MONGODB_URI:
    logger.error("MONGODB_URI environment variable is missing!")
    exit(1)

def parse_section(url: str, description: str) -> str:
    # 1. Parse from URL slug
    url_match = re.search(r"section-([a-zA-Z0-9]+)", url, re.IGNORECASE)
    if url_match:
        return url_match.group(1).upper()
    
    # 2. Fallback: Parse from Description text
    desc_match = re.search(r"\b(?:section|sec\b\.?)\s*([a-zA-Z0-9]+)", description, re.IGNORECASE)
    if desc_match:
        return desc_match.group(1).upper()
    
    return ""

def load_data(csv_path: str):
    logger.info(f"Connecting to MongoDB...")
    try:
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        logger.info("Successfully connected to primary MongoDB.")
    except Exception as e:
        logger.warning(f"Failed to connect to primary MongoDB: {e}. Falling back to local MongoDB.")
        client = MongoClient("mongodb://127.0.0.1:27017/ipc_finder")
    try:
        db = client.get_default_database()
    except Exception:
        db = client["ipc_finder"]
    collection = db["ipc_sections"]
    
    # Ensure indexes
    collection.create_index("section", unique=True)
    
    logger.info(f"Reading CSV from {csv_path}...")
    if not os.path.exists(csv_path):
        logger.error(f"CSV file not found at {csv_path}")
        return
        
    operations = []
    failed_rows = 0
    
    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            url = row.get("URL", "").strip()
            description = row.get("Description", "").strip()
            offense = row.get("Offense", "").strip()
            punishment = row.get("Punishment", "").strip()
            cognizable = row.get("Cognizable", "").strip()
            bailable = row.get("Bailable", "").strip()
            court = row.get("Court", "").strip()
            
            section = parse_section(url, description)
            if not section:
                logger.warning(f"Row {i+1} failed to parse section. URL: '{url}', Desc: '{description[:50]}...'")
                failed_rows += 1
                continue
                
            doc = {
                "section": section,
                "url": url,
                "offense": offense,
                "punishment": punishment,
                "cognizable": cognizable,
                "bailable": bailable,
                "court": court,
                "description": description,
                "source": "ingested_csv",
                "ingested_at": datetime.utcnow()
            }
            
            operations.append(
                UpdateOne(
                    {"section": section},
                    {"$set": doc},
                    upsert=True
                )
            )
            
    if operations:
        logger.info(f"Upserting {len(operations)} sections into MongoDB...")
        res = collection.bulk_write(operations)
        logger.info(f"Completed! Upserted: {res.upserted_count}, Modified: {res.modified_count}")
    else:
        logger.info("No valid records found to upsert.")
        
    if failed_rows > 0:
        logger.warning(f"Total rows that failed section parsing: {failed_rows}")

if __name__ == "__main__":
    import sys
    csv_file = sys.argv[1] if len(sys.argv) > 1 else "data/FIR_DATASET.csv"
    load_data(csv_file)
