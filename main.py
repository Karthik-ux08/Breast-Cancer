import os
import logging
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session

# Import database module
from database import (
    init_db, get_db, SessionLocal,
    get_threads, get_thread, create_thread, update_thread_title, delete_thread,
    get_messages, create_message, get_memories, create_or_update_memory_facts,
    delete_memory_fact, clear_memories
)

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("backend")

# Initialize FastAPI App
app = FastAPI(title="AskFirst Chat Backend", description="FastAPI Backend with SQLite & Universal Memory")

# Enable CORS for frontend interaction
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized successfully.")

# Pydantic Schemas
class ThreadCreate(BaseModel):
    title: Optional[str] = "New Chat"

class ThreadResponse(BaseModel):
    id: int
    title: str
    created_at: str

    class Config:
        from_attributes = True

class MessageCreate(BaseModel):
    content: str

class MessageResponse(BaseModel):
    id: int
    thread_id: int
    role: str
    content: str
    created_at: str

    class Config:
        from_attributes = True

class MemoryFactResponse(BaseModel):
    id: int
    fact: str
    updated_at: str

    class Config:
        from_attributes = True


# --- LLM Service Helper ---
def get_llm_client():
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    
    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            # Fallback to general environment key or raise
            api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            logger.warning("GEMINI_API_KEY is not set.")
            return "gemini", None
        
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        return "gemini", genai
        
    elif provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            logger.warning("OPENAI_API_KEY is not set.")
            return "openai", None
        
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        return "openai", client
        
    elif provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            logger.warning("GROQ_API_KEY is not set.")
            return "groq", None
        
        from groq import Groq
        client = Groq(api_key=api_key)
        return "groq", client
        
    else:
        logger.error(f"Unknown LLM provider: {provider}")
        return provider, None


def call_llm_non_streaming(prompt: str, system_instruction: Optional[str] = None) -> str:
    """Helper to run a synchronous, non-streaming call to LLM (used for memory updates & titles)"""
    provider, client = get_llm_client()
    if not client:
        # Fallback dummy logic if API keys aren't set
        logger.error(f"API key missing for provider: {provider}. Returning fallback.")
        return "Unable to connect to LLM. Please verify API keys in your .env file."
        
    try:
        if provider == "gemini":
            model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
            config = {}
            if system_instruction:
                config["system_instruction"] = system_instruction
            
            model = client.GenerativeModel(model_name)
            response = model.generate_content(prompt, generation_config=config if system_instruction else None)
            return response.text.strip()
            
        elif provider == "openai":
            model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})
            messages.append({"role": "user", "content": prompt})
            
            response = client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
            
        elif provider == "groq":
            model_name = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})
            messages.append({"role": "user", "content": prompt})
            
            response = client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
    except Exception as e:
        logger.exception(f"Error in non-streaming LLM call: {e}")
        return f"Error: {str(e)}"


# --- Universal Memory Extraction Tasks ---

def extract_and_update_memories(user_msg: str, assistant_msg: str):
    """Background task to extract memory facts and save them to DB"""
    logger.info("Starting memory update background task...")
    
    # 1. Fetch current facts from a fresh DB session
    db = SessionLocal()
    try:
        current_facts = get_memories(db)
        facts_list_str = "\n".join([f"- {f.fact}" for f in current_facts]) if current_facts else "No existing facts."
        
        prompt = f"""Current facts about the user:
{facts_list_str}

New conversation turn:
User: {user_msg}
Assistant: {assistant_msg}
"""
        
        system_instruction = """You are an AI memory manager. Your job is to maintain a concise, up-to-date list of key facts about the user.
Generate the updated list of facts about the user. 
Guidelines:
- Keep the facts concise, objective, and write in the third person (e.g. "User is...", "User prefers...").
- Only keep facts that are useful for personalizing future conversations (e.g., names, preferences, interests, location, background details).
- Update any facts that have changed (e.g., if the user moved, change their location).
- Remove facts that are no longer true.
- Do not include temporary conversation details (e.g., "User asked about a database bug").
- Limit the total list to 15 key facts.

Respond with each fact on a new line starting with a bullet point '- '. If there are no facts, reply with 'No facts'. Do NOT add other formatting, intros, or explanations."""

        response_text = call_llm_non_streaming(prompt, system_instruction=system_instruction)
        logger.info(f"Memory update LLM response:\n{response_text}")
        
        lines = response_text.strip().split("\n")
        new_facts = []
        for line in lines:
            line = line.strip()
            if line.startswith("- "):
                fact = line[2:].strip()
                if fact and fact.lower() != "no facts":
                    new_facts.append(fact)
                    
        # Update database
        if new_facts:
            # We clear out obsolete ones by doing a full sync:
            # For simplicity, since the LLM gives us the *entire* updated list of facts,
            # we can clear existing memories and insert the new list!
            # This is extremely clean and ensures consistency with the LLM's state.
            clear_memories(db)
            create_or_update_memory_facts(db, new_facts)
            logger.info(f"Memory updated with {len(new_facts)} facts.")
        else:
            if "no facts" in response_text.lower() and current_facts:
                clear_memories(db)
                logger.info("Cleared all memories as requested by model output.")
                
    except Exception as e:
        logger.exception(f"Error in extract_and_update_memories background task: {e}")
    finally:
        db.close()


def generate_title_for_thread(thread_id: int, first_msg: str):
    """Background task to generate thread title based on the first user message"""
    logger.info(f"Generating title for thread {thread_id}...")
    prompt = f"Generate a short, concise 3-5 word title for a chat thread starting with this message: '{first_msg}'. Respond with ONLY the title, no quotes, no markdown, no other text."
    title = call_llm_non_streaming(prompt)
    title = title.strip().replace('"', '').replace("'", "")
    
    # Fallback to truncated message if generation failed or returned error
    if not title or title.startswith("Error:"):
        title = first_msg[:30] + "..." if len(first_msg) > 30 else first_msg
        
    db = SessionLocal()
    try:
        update_thread_title(db, thread_id, title)
        logger.info(f"Thread {thread_id} title updated to: {title}")
    except Exception as e:
        logger.exception(f"Failed to update thread title: {e}")
    finally:
        db.close()


# --- API Routes ---

@app.get("/api/threads", response_model=List[ThreadResponse])
def get_all_threads_endpoint(db: Session = Depends(get_db)):
    threads = get_threads(db)
    # Serialize datetime to string
    return [{"id": t.id, "title": t.title, "created_at": t.created_at.isoformat()} for t in threads]


@app.post("/api/threads", response_model=ThreadResponse)
def create_new_thread_endpoint(payload: ThreadCreate, db: Session = Depends(get_db)):
    t = create_thread(db, payload.title)
    return {"id": t.id, "title": t.title, "created_at": t.created_at.isoformat()}


@app.get("/api/threads/{thread_id}/messages", response_model=List[MessageResponse])
def get_thread_messages_endpoint(thread_id: int, db: Session = Depends(get_db)):
    t = get_thread(db, thread_id)
    if not t:
        raise HTTPException(status_code=404, detail="Thread not found")
    messages = get_messages(db, thread_id)
    return [{"id": m.id, "thread_id": m.thread_id, "role": m.role, "content": m.content, "created_at": m.created_at.isoformat()} for m in messages]


@app.delete("/api/threads/{thread_id}")
def delete_thread_endpoint(thread_id: int, db: Session = Depends(get_db)):
    success = delete_thread(db, thread_id)
    if not success:
        raise HTTPException(status_code=404, detail="Thread not found")
    return {"status": "success", "message": "Thread deleted"}


@app.post("/api/threads/{thread_id}/messages")
def post_message_and_stream_response(
    thread_id: int, 
    payload: MessageCreate, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    # 1. Verify thread exists
    t = get_thread(db, thread_id)
    if not t:
        raise HTTPException(status_code=404, detail="Thread not found")
        
    # 2. Save User Message
    user_msg = create_message(db, thread_id, "user", payload.content)
    
    # 3. If this is the first message in the thread, trigger background title generation
    history = get_messages(db, thread_id)
    if len(history) == 1:
        background_tasks.add_task(generate_title_for_thread, thread_id, payload.content)
        
    # 4. Fetch memory context and format system instruction
    memories = get_memories(db)
    memory_context = ""
    if memories:
        memory_context = "Facts you remember about the user from previous chats:\n" + "\n".join([f"- {m.fact}" for m in memories])
    else:
        memory_context = "No previous facts known about the user yet."
        
    system_instruction = f"""You are a helpful, intelligent AI assistant. 
Universal Memory Context:
{memory_context}

Guidelines:
- Leverage the Universal Memory Context to personalize your answers and naturally reference facts where appropriate.
- Do NOT explicitly state "Based on my memory context" or "According to my records". Keep it natural.
- Help the user with their queries accurately."""

    provider, client = get_llm_client()
    
    # Define generator for streaming
    def event_generator():
        nonlocal provider, client
        full_response = ""
        
        # If API Keys are not set, yield dummy placeholder text
        if not client:
            error_msg = f"\n\n*(Note: {provider.upper()}_API_KEY is not configured in .env. Showing local simulation response.)*\n\nHello! I see you said: '{payload.content}'. To chat with a live LLM, please configure your API key in the `.env` file and restart the backend. \n\nHere is what I remember about you from our database:\n"
            if memories:
                for m in memories:
                    error_msg += f"- {m.fact}\n"
            else:
                error_msg += "(No memory facts stored yet. Try telling me something personal like 'My name is John' or 'I like Python' to trigger memory persistence.)\n"
            
            for word in error_msg.split(" "):
                yield word + " "
                import time
                time.sleep(0.04) # Simulate network lag
            full_response = error_msg
        else:
            try:
                if provider == "gemini":
                    model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
                    # Prep history for Gemini format
                    # History does NOT include system instruction (it's passed as a separate config parameter)
                    # Exclude the latest user message because we pass it as the final generation call
                    gemini_contents = []
                    for m in history[:-1]:
                        role = "user" if m.role == "user" else "model"
                        gemini_contents.append({"role": role, "parts": [m.content]})
                    
                    # Add current user message
                    gemini_contents.append({"role": "user", "parts": [payload.content]})
                    
                    model = client.GenerativeModel(
                        model_name, 
                        system_instruction=system_instruction
                    )
                    
                    response_stream = model.generate_content(gemini_contents, stream=True)
                    for chunk in response_stream:
                        if chunk.text:
                            full_response += chunk.text
                            yield chunk.text
                            
                elif provider == "openai":
                    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                    openai_messages = [{"role": "system", "content": system_instruction}]
                    for m in history[:-1]:
                        openai_messages.append({"role": m.role, "content": m.content})
                    openai_messages.append({"role": "user", "content": payload.content})
                    
                    response_stream = client.chat.completions.create(
                        model=model_name,
                        messages=openai_messages,
                        stream=True
                    )
                    for chunk in response_stream:
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            full_response += delta.content
                            yield delta.content
                            
                elif provider == "groq":
                    model_name = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
                    groq_messages = [{"role": "system", "content": system_instruction}]
                    for m in history[:-1]:
                        groq_messages.append({"role": m.role, "content": m.content})
                    groq_messages.append({"role": "user", "content": payload.content})
                    
                    response_stream = client.chat.completions.create(
                        model=model_name,
                        messages=groq_messages,
                        stream=True
                    )
                    for chunk in response_stream:
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            full_response += delta.content
                            yield delta.content
                            
            except Exception as e:
                logger.exception(f"Error streaming from LLM: {e}")
                err_text = f"\n\nError calling LLM provider: {str(e)}"
                yield err_text
                full_response += err_text
                
        # 5. Save assistant response to DB using a dedicated session
        db_writer = SessionLocal()
        try:
            create_message(db_writer, thread_id, "assistant", full_response)
            logger.info(f"Saved assistant message for thread {thread_id}")
            
            # 6. Trigger memory extraction in background if client was active and API key exists
            if client:
                # We can add this to background tasks so the stream response returns instantly without holding
                background_tasks.add_task(extract_and_update_memories, payload.content, full_response)
            else:
                # Local keyless simulation memory update for user testing
                simulated_facts = []
                content_lower = payload.content.lower()
                if "my name is" in content_lower:
                    name = payload.content.split("is")[-1].strip().rstrip(".")
                    simulated_facts.append(f"User's name is {name}")
                if "i like" in content_lower:
                    pref = payload.content.split("like")[-1].strip().rstrip(".")
                    simulated_facts.append(f"User likes {pref}")
                if "i am learning" in content_lower:
                    learn = payload.content.split("learning")[-1].strip().rstrip(".")
                    simulated_facts.append(f"User is learning {learn}")
                
                if simulated_facts:
                    create_or_update_memory_facts(db_writer, simulated_facts)
                    logger.info(f"Local simulation added facts: {simulated_facts}")
        except Exception as ex:
            logger.exception(f"Failed to save assistant message in stream callback: {ex}")
        finally:
            db_writer.close()

    return StreamingResponse(event_generator(), media_type="text/plain")


# --- Memory Endpoints ---

@app.get("/api/memories", response_model=List[MemoryFactResponse])
def get_all_memories_endpoint(db: Session = Depends(get_db)):
    memories = get_memories(db)
    return [{"id": m.id, "fact": m.fact, "updated_at": m.updated_at.isoformat()} for m in memories]


@app.delete("/api/memories/{fact_id}")
def delete_memory_fact_endpoint(fact_id: int, db: Session = Depends(get_db)):
    success = delete_memory_fact(db, fact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory fact not found")
    return {"status": "success", "message": "Memory fact deleted"}


@app.post("/api/memories/clear")
def clear_all_memories_endpoint(db: Session = Depends(get_db)):
    clear_memories(db)
    return {"status": "success", "message": "All memories cleared"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    logger.info(f"Starting server on port {port}...")
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
