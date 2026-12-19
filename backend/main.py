import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.mongodb import MongoDBSaver

from backend.config import settings
from backend.db.mongo import get_mongo_client
from backend.routers import auth, sessions, chat

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize checkpointer
    logger.info("Initializing MongoDB checkpointer...")
    try:
        client = get_mongo_client()
        checkpointer = MongoDBSaver(client)
        logger.info("MongoDB checkpointer initialized successfully.")
    except Exception as e:
        logger.error(f"Error during startup checkpointer initialization: {str(e)}")
        
    yield
    
    # Clean up connections
    logger.info("Shutting down FastAPI app. Cleaning up MongoClient connection...")
    try:
        client = get_mongo_client()
        client.close()
    except Exception as e:
        logger.error(f"Error closing MongoClient connection: {str(e)}")

app = FastAPI(
    title="IPC Finder - Personal Legal RAG Assistant API",
    description="Backend service for predicting IPC sections based on crime incidents using dense & sparse Pinecone hybrid search and Groq final response generation.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configurations to support Next.js local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "https://ipc-finder-eight.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(chat.router)

@app.get("/")
def read_root():
    return {"message": "IPC Finder API is running."}
