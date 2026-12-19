import os
from dotenv import load_dotenv

# Load env variables in local dev
load_dotenv()

class Settings:
    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017/ipc_finder")
    PINECONE_API_KEY: str = os.getenv("PINECONE_API_KEY", "")
    PINECONE_INDEX: str = os.getenv("PINECONE_INDEX", "ipc-sections")
    
    RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
    RESEND_FROM_EMAIL: str = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_REWRITE_MODEL: str = os.getenv("GROQ_REWRITE_MODEL", "llama-3.1-8b-instant")
    GROQ_GENERATE_MODEL: str = os.getenv("GROQ_GENERATE_MODEL", "llama-3.3-70b-versatile")
    
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    COHERE_API_KEY: str = os.getenv("COHERE_API_KEY", "")
    
    JWT_SECRET: str = os.getenv("JWT_SECRET", "default_secret_key_minimum_32_characters")
    
    SIMILARITY_THRESHOLD: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.575"))
    RERANK_THRESHOLD: float = float(os.getenv("RERANK_THRESHOLD", "0.4"))
    SPLIT_THRESHOLD_TOKENS: int = int(os.getenv("SPLIT_THRESHOLD_TOKENS", "850"))
    ANSWER_CACHE_TTL_SECONDS: int = int(os.getenv("ANSWER_CACHE_TTL_SECONDS", "900"))

settings = Settings()
