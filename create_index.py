import os
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

load_dotenv("backend/.env")
load_dotenv()

api_key = os.getenv("PINECONE_API_KEY")

if not api_key:
    raise ValueError("Pinecone API key not found in .env file")

pc = Pinecone(api_key=api_key)

if not pc.has_index("ipc-sections"):
    pc.create_index(
        name="ipc-sections",
        dimension=1536,
        metric="dotproduct",
        spec=ServerlessSpec(
            cloud="aws",
            region="us-east-1"
        )
    )
    print("Index created successfully!")
else:
    print("Index already exists!")