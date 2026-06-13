import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chat_app.db")

# SQLite connection configuration (check_same_thread is needed for SQLite multi-thread access)
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Models
class Thread(Base):
    __tablename__ = "threads"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, default="New Chat")
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    messages = relationship("Message", back_populates="thread", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(Integer, ForeignKey("threads.id"), nullable=False)
    role = Column(String, nullable=False)  # 'user' or 'assistant'
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    thread = relationship("Thread", back_populates="messages")


class MemoryFact(Base):
    __tablename__ = "memory_facts"

    id = Column(Integer, primary_key=True, index=True)
    fact = Column(String, nullable=False, unique=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Initialization function
def init_db():
    Base.metadata.create_all(bind=engine)


# Session dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# CRUD Helpers
def get_threads(db):
    return db.query(Thread).order_by(Thread.created_at.desc()).all()


def get_thread(db, thread_id: int):
    return db.query(Thread).filter(Thread.id == thread_id).first()


def create_thread(db, title: str = "New Chat"):
    db_thread = Thread(title=title)
    db.add(db_thread)
    db.commit()
    db.refresh(db_thread)
    return db_thread


def update_thread_title(db, thread_id: int, title: str):
    db_thread = get_thread(db, thread_id)
    if db_thread:
        db_thread.title = title
        db.commit()
        db.refresh(db_thread)
    return db_thread


def delete_thread(db, thread_id: int):
    db_thread = get_thread(db, thread_id)
    if db_thread:
        db.delete(db_thread)
        db.commit()
        return True
    return False


def get_messages(db, thread_id: int):
    return db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at.asc()).all()


def create_message(db, thread_id: int, role: str, content: str):
    db_message = Message(thread_id=thread_id, role=role, content=content)
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    return db_message


def get_memories(db):
    return db.query(MemoryFact).order_by(MemoryFact.updated_at.desc()).all()


def create_or_update_memory_facts(db, facts: list[str]):
    # Facts are incoming strings. We want to insert them.
    # To keep things clean, let's upsert them or check duplicates.
    existing_facts = {f.fact: f for f in db.query(MemoryFact).all()}
    
    new_facts_saved = []
    for fact_str in facts:
        fact_str = fact_str.strip()
        if not fact_str:
            continue
        if fact_str in existing_facts:
            # Touch the updated_at timestamp
            existing_facts[fact_str].updated_at = datetime.utcnow()
            new_facts_saved.append(existing_facts[fact_str])
        else:
            new_fact = MemoryFact(fact=fact_str)
            db.add(new_fact)
            new_facts_saved.append(new_fact)
            
    db.commit()
    return new_facts_saved


def delete_memory_fact(db, fact_id: int):
    db_fact = db.query(MemoryFact).filter(MemoryFact.id == fact_id).first()
    if db_fact:
        db.delete(db_fact)
        db.commit()
        return True
    return False


def clear_memories(db):
    db.query(MemoryFact).delete()
    db.commit()
