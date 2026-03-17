from fastapi import APIRouter, HTTPException, Depends, Response
from sqlalchemy.orm import Session
from database.db import get_db
from models.user_model import User
from utils.authentication import hash_password, verify_password, create_access_token, create_refresh_token
from schemas.users_schema import UserRegister, UserLogin
from models.chat_model import ChatSession
from utils.authentication import ACCESS_TOKEN_EXPIRE_MINUTES
from utils.authentication import get_current_user

router = APIRouter()


@router.post("/register")
async def register_user(user: UserRegister, db: Session = Depends(get_db)):
    try:
        db_user = db.query(User).filter(User.email == str(user.email)).first()
        if db_user:
            raise HTTPException(status_code=400, detail="Email already registered")

        new_user = User(
            username=user.username,
            email=user.email,
            hashed_password=hash_password(user.password)
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return {"status": 200, "message": "User registered successfully"}

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/login")
async def login_user(user: UserLogin, response: Response, db: Session = Depends(get_db)):
    try:
        db_user = db.query(User).filter(User.username == user.username).first()

        if not db_user:
            raise HTTPException(status_code=404, detail="Invalid Username or Password")

        if not verify_password(user.password, str(db_user.hashed_password)):
            raise HTTPException(status_code=401, detail="Invalid Username or Password")

        access_token = create_access_token({"sub": str(db_user.id)})
        refresh_token = create_refresh_token({"sub": str(db_user.id)})  # ← separate token

        sessions = db.query(ChatSession).filter(
            ChatSession.user_id == db_user.id
        ).order_by(ChatSession.created_at.desc()).all()

        # Set access token cookie
        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            secure=False,       #set False for localhost, True in production
            samesite="lax",
            expires=ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )

        # Set refresh token cookie
        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            secure=False,         # set False for localhost, True in production
            samesite="lax",
            expires=ACCESS_TOKEN_EXPIRE_MINUTES * 60 * 2
        )

        return {
            "status": 200,
            "message": "User logged in successfully",
            "user": {
                "id": db_user.id,
                "username": db_user.username,
                "email": db_user.email,
            },
            "sessions": [
                {
                    "session_id": s.session_id,
                    "title": str(s.title),
                    "created_at": s.created_at
                }
                for s in sessions
            ]
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


#clears both cookies
@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    return {"status": 200, "message": "Logged out successfully"}


#get current user + sessions from cookie
@router.get("/me")
async def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = db.query(ChatSession).filter(
        ChatSession.user_id == current_user.id
    ).order_by(ChatSession.created_at.desc()).all()

    return {
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
        },
        "sessions": [
            {
                "session_id": s.session_id,
                "title": str(s.title),
                "created_at": s.created_at
            }
            for s in sessions
        ]
    }
    