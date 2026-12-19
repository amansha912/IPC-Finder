import os
import logging
from datetime import datetime
import tiktoken
from pymongo import MongoClient
from pinecone import Pinecone, ServerlessSpec
from pinecone_text.sparse import BM25Encoder
import cohere
from dotenv import load_dotenv

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Load env variables
load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")
SPLIT_THRESHOLD = int(os.getenv("SPLIT_THRESHOLD_TOKENS", 850))

if not all([MONGODB_URI, PINECONE_API_KEY, PINECONE_INDEX, COHERE_API_KEY]):
    logger.error("Missing required environment variables in .env (MONGODB_URI, PINECONE_API_KEY, PINECONE_INDEX, COHERE_API_KEY)!")
    exit(1)

def split_text(text: str, max_tokens: int = 850, overlap_pct: float = 0.15) -> list[str]:
    enc = tiktoken.get_encoding("cl100k_base")
    tokens = enc.encode(text)
    if len(tokens) <= max_tokens:
        return [text]
    
    # Split by paragraph
    paragraphs = text.split("\n\n")
    if len(paragraphs) == 1:
        paragraphs = text.split("\n")
        
    chunks = []
    current_chunk = []
    current_tokens = 0
    overlap_tokens = int(max_tokens * overlap_pct)
    
    for para in paragraphs:
        para_tokens = len(enc.encode(para))
        if para_tokens > max_tokens:
            # Split sentence-wise if paragraph is too large
            sentences = para.split(". ")
            for sent in sentences:
                sent_tokens = len(enc.encode(sent))
                if current_tokens + sent_tokens > max_tokens:
                    if current_chunk:
                        chunks.append(". ".join(current_chunk) + ".")
                    current_chunk = [sent]
                    current_tokens = sent_tokens
                else:
                    current_chunk.append(sent)
                    current_tokens += sent_tokens
        elif current_tokens + para_tokens > max_tokens:
            if current_chunk:
                chunks.append("\n\n".join(current_chunk))
            # Keep last paragraphs for overlap
            overlap_chunk = []
            overlap_t = 0
            for p in reversed(current_chunk):
                p_t = len(enc.encode(p))
                if overlap_t + p_t < overlap_tokens:
                    overlap_chunk.insert(0, p)
                    overlap_t += p_t
                else:
                    break
            current_chunk = overlap_chunk + [para]
            current_tokens = overlap_t + para_tokens
        else:
            current_chunk.append(para)
            current_tokens += para_tokens
            
    if current_chunk:
        chunks.append("\n\n".join(current_chunk))
    return chunks

def embed_and_upsert():
    # 1. Fetch data from MongoDB
    logger.info("Fetching IPC sections from MongoDB...")
    try:
        mongo_client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=3000)
        mongo_client.admin.command("ping")
        logger.info("Successfully connected to primary MongoDB.")
    except Exception as e:
        logger.warning(f"Failed to connect to primary MongoDB: {e}. Falling back to local MongoDB.")
        mongo_client = MongoClient("mongodb://127.0.0.1:27017/ipc_finder")
    try:
        db = mongo_client.get_default_database()
    except Exception:
        db = mongo_client["ipc_finder"]
    
    sections = list(db["ipc_sections"].find())
    if not sections:
        logger.error("No sections found in MongoDB! Run load_to_mongo.py first.")
        return

    # 2. Process and Chunk
    logger.info(f"Chunking descriptions with SPLIT_THRESHOLD={SPLIT_THRESHOLD}...")
    chunks_to_index = []
    
    for doc in sections:
        desc = doc.get("description", "")
        desc_chunks = split_text(desc, max_tokens=SPLIT_THRESHOLD)
        
        for idx, chunk_desc in enumerate(desc_chunks):
            section = doc["section"]
            offense = doc.get("offense", "")
            prefixed_text = f"IPC Section {section} — {offense}: {chunk_desc}"
            
            chunks_to_index.append({
                "section": section,
                "url": doc.get("url", ""),
                "offense": offense,
                "punishment": doc.get("punishment", ""),
                "cognizable": doc.get("cognizable", ""),
                "bailable": doc.get("bailable", ""),
                "court": doc.get("court", ""),
                "description": chunk_desc,
                "prefixed_text": prefixed_text,
                "chunk_index": idx,
                "parent_section": section if len(desc_chunks) > 1 else None,
                "source": doc.get("source", "ingested_csv"),
                "ingested_at": doc.get("ingested_at")
            })

    # 3. Fit BM25 Encoder
    logger.info("Fitting BM25Encoder on corpus...")
    corpus = [item["prefixed_text"] for item in chunks_to_index]
    bm25 = BM25Encoder()
    bm25.fit(corpus)
    
    # Save parameters for backend reuse
    os.makedirs("backend", exist_ok=True)
    bm25_params_path = "backend/bm25_params.json"
    bm25.dump(bm25_params_path)
    logger.info(f"Saved BM25 parameters to {bm25_params_path}")

    # 4. Connect to Pinecone
    logger.info("Connecting to Pinecone...")
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
    indexes = [idx.name for idx in pc.list_indexes()]
    if PINECONE_INDEX in indexes:
        idx_desc = pc.describe_index(PINECONE_INDEX)
        if idx_desc.dimension != 1024:
            logger.info(f"Deleting existing index '{PINECONE_INDEX}' (dimension {idx_desc.dimension}) to recreate with Cohere 1024 dimensions...")
            pc.delete_index(PINECONE_INDEX)
            indexes.remove(PINECONE_INDEX)
            
    if PINECONE_INDEX not in indexes:
        logger.info(f"Creating Pinecone index '{PINECONE_INDEX}' with 1024 dimensions...")
        pc.create_index(
            name=PINECONE_INDEX,
            dimension=1024,
            metric="dotproduct",
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1"
            )
        )
    
    index = pc.Index(PINECONE_INDEX)
    
    # 5. Generate embeddings and upsert in batches
    logger.info("Initializing Cohere Client...")
    cohere_client = cohere.Client(COHERE_API_KEY)
    
    batch_size = 50
    logger.info(f"Embedding and upserting in batches of {batch_size} using Cohere embed-english-v3.0...")
    
    for i in range(0, len(chunks_to_index), batch_size):
        batch = chunks_to_index[i:i+batch_size]
        texts_to_embed = [item["prefixed_text"] for item in batch]
        
        # Dense embeddings using Cohere
        res = cohere_client.embed(
            texts=texts_to_embed,
            model="embed-english-v3.0",
            input_type="search_document"
        )
        dense_vectors = res.embeddings
        
        # Sparse embeddings
        sparse_vectors = bm25.encode_documents(texts_to_embed)
        
        pinecone_records = []
        for idx, item in enumerate(batch):
            doc_id = f"{item['section']}_{item['chunk_index']}"
            sparse_val = sparse_vectors[idx]
            
            pinecone_records.append({
                "id": doc_id,
                "values": dense_vectors[idx],
                "sparse_values": sparse_val,
                "metadata": {
                    "section": item["section"],
                    "url": item["url"],
                    "offense": item["offense"],
                    "punishment": item["punishment"],
                    "cognizable": item["cognizable"],
                    "bailable": item["bailable"],
                    "court": item["court"],
                    "description": item["description"],
                    "text": item["prefixed_text"],
                    "source": item["source"],
                    "ingested_at": str(item["ingested_at"]),
                    "parent_section": item["parent_section"] or ""
                }
            })
            
        index.upsert(vectors=pinecone_records)
        logger.info(f"Upserted batch {i//batch_size + 1}/{(len(chunks_to_index)-1)//batch_size + 1}")
        
    logger.info("Pinecone hybrid upsert completed successfully using Cohere embeddings!")

if __name__ == "__main__":
    embed_and_upsert()
