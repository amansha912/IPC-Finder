import os
import json
import logging
from pinecone import Pinecone
from pinecone_text.sparse import BM25Encoder
from backend.config import settings

logger = logging.getLogger(__name__)

# Cache Pinecone objects at module scope
_pinecone_client = None
_pinecone_index = None
_bm25_encoder = None

def get_pinecone_client() -> Pinecone:
    global _pinecone_client
    if _pinecone_client is None:
        if not settings.PINECONE_API_KEY:
            raise ValueError("PINECONE_API_KEY environment variable is not set!")
        _pinecone_client = Pinecone(api_key=settings.PINECONE_API_KEY)
    return _pinecone_client

def get_pinecone_index():
    global _pinecone_index
    if _pinecone_index is None:
        pc = get_pinecone_client()
        _pinecone_index = pc.Index(settings.PINECONE_INDEX)
    return _pinecone_index

def get_bm25_encoder() -> BM25Encoder:
    global _bm25_encoder
    if _bm25_encoder is None:
        encoder = BM25Encoder()
        # Look for bm25_params.json in backend directory
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        params_path = os.path.join(base_dir, "bm25_params.json")
        
        if os.path.exists(params_path):
            logger.info(f"Loading BM25 parameters from {params_path}")
            encoder.load(params_path)
        else:
            logger.warning(f"bm25_params.json not found at {params_path}. Initializing default encoder.")
            # Fallback to default params trained on MS MARCO
            encoder = BM25Encoder.default()
            
        _bm25_encoder = encoder
    return _bm25_encoder

def hybrid_scale(dense: list[float], sparse: dict, alpha: float = 0.5):
    """
    Scale dense and sparse vectors according to alpha (0 <= alpha <= 1).
    alpha = 1: Pure dense
    alpha = 0: Pure sparse
    """
    scaled_dense = [v * alpha for v in dense]
    scaled_sparse = {
        "indices": sparse["indices"],
        "values": [v * (1.0 - alpha) for v in sparse["values"]]
    }
    return scaled_dense, scaled_sparse

def query_hybrid(dense_vector: list[float], query_text: str, top_k: int = 20, alpha: float = 0.5):
    """
    Query the Pinecone index using hybrid search.
    """
    index = get_pinecone_index()
    bm25 = get_bm25_encoder()
    
    # Generate query sparse vector
    sparse_vector = bm25.encode_queries(query_text)
    
    # Scale vectors
    scaled_dense, scaled_sparse = hybrid_scale(dense_vector, sparse_vector, alpha=alpha)
    
    # Query Pinecone
    response = index.query(
        vector=scaled_dense,
        sparse_vector=scaled_sparse,
        top_k=top_k,
        include_metadata=True
    )
    
    results = []
    for match in response.get("matches", []):
        results.append({
            "id": match.get("id"),
            "score": match.get("score", 0.0),
            "metadata": match.get("metadata", {})
        })
        
    return results
