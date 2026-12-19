import uuid
import logging
from datetime import datetime
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status
from backend.auth import get_current_user
from backend.db.mongo import get_collection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

class CreateSessionRequest(BaseModel):
    title: str = "New Chat"

class UpdateSessionRequest(BaseModel):
    title: str

@router.get("")
def list_sessions(current_user: str = Depends(get_current_user)):
    sessions_col = get_collection("sessions")
    cursor = sessions_col.find({"email": current_user}).sort("updated_at", -1)
    
    sessions = []
    for s in cursor:
        sessions.append({
            "session_id": s["session_id"],
            "email": s["email"],
            "title": s["title"],
            "created_at": s["created_at"].isoformat() if isinstance(s["created_at"], datetime) else s["created_at"],
            "updated_at": s["updated_at"].isoformat() if isinstance(s["updated_at"], datetime) else s["updated_at"]
        })
    return sessions

@router.post("")
def create_session(payload: CreateSessionRequest, current_user: str = Depends(get_current_user)):
    session_id = str(uuid.uuid4())
    sessions_col = get_collection("sessions")
    
    doc = {
        "session_id": session_id,
        "email": current_user,
        "title": payload.title,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    
    sessions_col.insert_one(doc)
    doc["_id"] = str(doc["_id"])
    doc["created_at"] = doc["created_at"].isoformat()
    doc["updated_at"] = doc["updated_at"].isoformat()
    return doc

@router.put("/{session_id}")
def update_session(session_id: str, payload: UpdateSessionRequest, current_user: str = Depends(get_current_user)):
    sessions_col = get_collection("sessions")
    session = sessions_col.find_one({"session_id": session_id, "email": current_user})
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found."
        )
        
    sessions_col.update_one(
        {"session_id": session_id},
        {"$set": {"title": payload.title, "updated_at": datetime.utcnow()}}
    )
    return {"session_id": session_id, "title": payload.title}

@router.delete("/{session_id}")
def delete_session(session_id: str, current_user: str = Depends(get_current_user)):
    sessions_col = get_collection("sessions")
    session = sessions_col.find_one({"session_id": session_id, "email": current_user})
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found."
        )
        
    sessions_col.delete_one({"session_id": session_id})
    
    # Also delete all messages of this session
    messages_col = get_collection("messages")
    messages_col.delete_many({"session_id": session_id})
    
    return {"message": "Session and its messages deleted successfully."}

@router.get("/{session_id}/messages")
def list_messages(session_id: str, current_user: str = Depends(get_current_user)):
    # Verify ownership of session
    sessions_col = get_collection("sessions")
    session = sessions_col.find_one({"session_id": session_id, "email": current_user})
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found."
        )
        
    messages_col = get_collection("messages")
    cursor = messages_col.find({"session_id": session_id}).sort("created_at", 1)
    
    messages = []
    for m in cursor:
        msg = {
            "message_id": str(m["_id"]),
            "session_id": m["session_id"],
            "role": m["role"],
            "content": m["content"],
            "created_at": m["created_at"].isoformat() if isinstance(m["created_at"], datetime) else m["created_at"]
        }
        if "predicted_sections" in m:
            msg["predicted_sections"] = m["predicted_sections"]
        if "request_id" in m:
            msg["request_id"] = m["request_id"]
        messages.append(msg)
        
    return messages
