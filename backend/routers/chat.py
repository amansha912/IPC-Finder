import uuid
import json
import logging
from datetime import datetime
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from langgraph.checkpoint.mongodb import MongoDBSaver

from backend.auth import get_current_user
from backend.db.mongo import get_mongo_client, get_collection
from backend.graph.chat_graph import build_graph

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])

class ChatRequest(BaseModel):
    session_id: str
    user_query: str

@router.post("/api/chat/stream")
def chat_stream(payload: ChatRequest, current_user: str = Depends(get_current_user)):
    session_id = payload.session_id.strip()
    user_query = payload.user_query.strip()
    
    # Verify ownership of session
    sessions_col = get_collection("sessions")
    session = sessions_col.find_one({"session_id": session_id, "email": current_user})
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found."
        )
        
    request_id = str(uuid.uuid4())
    
    # Initialize checkpointer and compile graph
    client = get_mongo_client()
    checkpointer = MongoDBSaver(client)
    graph = build_graph().compile(checkpointer=checkpointer)
    
    # Update session's updated_at timestamp
    sessions_col.update_one(
        {"session_id": session_id},
        {"$set": {"updated_at": datetime.utcnow()}}
    )

    async def event_generator():
        # Yield initial guardrail stage
        yield f"event: stage\ndata: {json.dumps({'stage': 'guardrail'})}\n\n"
        
        config = {"configurable": {"thread_id": session_id}}
        inputs = {
            "session_id": session_id,
            "request_id": request_id,
            "email": current_user,
            "user_query": user_query,
            # Reset all internal state so checkpointed values from
            # the previous query don't short-circuit pipeline nodes
            "rewritten_query": "",
            "retrieved_sections": [],
            "reranked_sections": [],
            "predicted_sections": [],
            "final_answer": "",
            "is_safe": True,
            "fallback_triggered": False,
            "latencies": {},
            "stages_log": [],
            "token_usage": {},
            "cache_hits": {}
        }
        
        final_state = {}
        
        try:
            # Run graph using async stream updates mode
            async for event in graph.astream(inputs, config, stream_mode="updates"):
                node_name = list(event.keys())[0]
                node_output = event[node_name]
                
                # Merge outputs into final state
                final_state.update(node_output)
                
                if node_name == "guardrail_node":
                    yield f"event: stage\ndata: {json.dumps({'stage': 'rewrite'})}\n\n"
                elif node_name == "rewrite_node":
                    yield f"event: stage\ndata: {json.dumps({'stage': 'retrieve'})}\n\n"
                elif node_name == "retrieve_node":
                    # If answer cache hit, it short-circuits predicted_sections immediately
                    if node_output.get("cache_hits", {}).get("answer"):
                        yield f"event: stage\ndata: {json.dumps({'stage': 'persist'})}\n\n"
                    else:
                        yield f"event: stage\ndata: {json.dumps({'stage': 'rerank'})}\n\n"
                elif node_name == "rerank_node":
                    yield f"event: stage\ndata: {json.dumps({'stage': 'generate'})}\n\n"
                elif node_name == "generate_node":
                    yield f"event: stage\ndata: {json.dumps({'stage': 'persist'})}\n\n"
                    
            # Complete: yield the final 5-card result payload
            predicted_sections = final_state.get("predicted_sections", [])
            final_answer = final_state.get("final_answer", "")
            
            result_payload = {
                "predicted_sections": predicted_sections,
                "final_answer": final_answer,
                "request_id": request_id
            }
            yield f"event: result\ndata: {json.dumps(result_payload)}\n\n"
            
        except Exception as err:
            logger.error(f"Error streaming chat graph execution: {str(err)}")
            err_payload = {"error": "An internal error occurred during processing."}
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"
            

    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@router.get("/api/debug/{request_id}")
def get_debug_logs(request_id: str, current_user: str = Depends(get_current_user)):
    logs_col = get_collection("logs")
    log_entry = logs_col.find_one({"request_id": request_id, "email": current_user})
    
    if not log_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug information not found for this request."
        )
        
    debug_payload = log_entry.get("debug_payload", {})
    return debug_payload
