from fastapi import APIRouter, UploadFile, File, Form, Depends
from fastapi.responses import JSONResponse
from typing import List, Optional
from sqlalchemy.orm import Session
from database.db import get_db
from models.user_model import User
from models.chat_model import ChatSession, ChatMessage, UploadedFile
from utils.authentication import get_current_user
import uuid

router = APIRouter()


# Create new session
@router.post("/chat-bot/session")
async def create_session(current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    session_id = str(uuid.uuid4())
    new_session = ChatSession(
        session_id=session_id,
        user_id=current_user.id,
        title="New Chat"
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return {
        "status": 200,
        "session_id": session_id,
        "title": new_session.title
    }


#Send a message in a session
@router.post("/chat-bot/{session_id}/message")
async def chat_bot(session_id: str,message: str = Form(...),files: Optional[List[UploadFile]] = File(default=None),current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    # Verify session belongs to this user
    session = db.query(ChatSession).filter(
        ChatSession.session_id == session_id,
        ChatSession.user_id == current_user.id
    ).first()

    if not session:
        return JSONResponse(status_code=404, content={"error": "Session not found"})

    # Set title from first message
    if str(session.title) == "New Chat":
        session.title = str(message[:50])
        db.commit()

    # Save user message
    user_msg = ChatMessage(
        session_id=session_id,
        role="user",
        content=message
    )
    db.add(user_msg)
    db.flush()  # get user_msg.id before commit

    # Save files if any
    filenames = []
    if files:
        for file in files:
            filename = file.filename or "unnamed_file"
            file_data = await file.read()
            db.add(UploadedFile(
                message_id=user_msg.id,
                filename=filename,
                file_data=file_data
            ))
            filenames.append(filename)

    # Bot reply
    bot_reply = f"Hello {current_user.username}! You said: {message}"
    if filenames:
        bot_reply += f" and you uploaded: {', '.join(filenames)}"

    db.add(ChatMessage(
        session_id=session_id,
        role="bot",
        content=bot_reply
    ))
    db.commit()

    return {
        "status": 200,
        "session_id": session_id,
        "reply": bot_reply,
        "filenames": filenames
    }

# Get all sessions for logged in user
@router.get("/chat-bot/sessions")
async def get_sessions(current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    
    sessions = db.query(ChatSession).filter(
        ChatSession.user_id == current_user.id
    ).order_by(ChatSession.created_at.desc()).all()

    return {
        "status": 200,
        "sessions": [
            {
                "session_id": s.session_id,
                "title": s.title,
                "created_at": s.created_at
            }
            for s in sessions
        ]
    }


#Get all messages in a session
@router.get("/chat-bot/{session_id}/messages")
async def get_messages(session_id: str,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    
    # Verify session belongs to this user
    session = db.query(ChatSession).filter(
        ChatSession.session_id == session_id,
        ChatSession.user_id == current_user.id
    ).first()

    if not session:
        return JSONResponse(status_code=404, content={"error": "Session not found"})

    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(ChatMessage.created_at).all()

    return {
        "status": 200,
        "session_id": session_id,
        "title": session.title,
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "created_at": msg.created_at,
                "files": [{
                    "id": f.id,
                    "filename": f.filename
                    } for f in msg.files]
            }
            for msg in messages
        ]
    }


#Delete a session
@router.delete("/chat-bot/{session_id}")
async def delete_session(session_id: str,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    
    session = db.query(ChatSession).filter(
        ChatSession.session_id == session_id,
        ChatSession.user_id == current_user.id
    ).first()

    if not session:
        return JSONResponse(status_code=404, content={"error": "Session not found"})

    db.delete(session)
    db.commit()
    return {"status": 200, "message": "Session deleted"}


#route to delete a file for any session in database
@router.delete("/chat-bot/file/{file_id}")
async def delete_file(file_id: int,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    file = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
    
    if not file:
        return JSONResponse(status_code=404, content={"error": "File not found"});
    
     # Verify file belongs to this user via message → session → user
    message = db.query(ChatMessage).filter(ChatMessage.id == file.message_id).first()
    session = db.query(ChatSession).filter(ChatSession.session_id == message.session_id,ChatSession.user_id == current_user.id).first()

    if not session:
        return JSONResponse(status_code=403, content={"error": "Unauthorized"})

    db.delete(file)
    db.commit()
    
    return {
        "status": 200, 
        "message": "File deleted"
        }
    