from .db import Base, engine

def init_db():
    from models.user_model import User
    from models.chat_model import ChatSession, ChatMessage, UploadedFile
    Base.metadata.create_all(bind=engine)