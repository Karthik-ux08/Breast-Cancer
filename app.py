import os
import sys
import socket
import subprocess
import time
import requests
import streamlit as st
from dotenv import load_dotenv

# Load configuration
load_dotenv()

FASTAPI_URL = os.getenv("FASTAPI_URL", "https://ask-ai-6qtps8s4umcnwgsrspebca.streamlit.app/")

def start_backend():
    # Parse port from FASTAPI_URL
    port = 8000
    if "localhost" in FASTAPI_URL or "127.0.0.1" in FASTAPI_URL:
        try:
            port = int(FASTAPI_URL.split(":")[-1].split("/")[0])
        except Exception:
            pass
        
        # Check if port is already open
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            is_running = s.connect_ex(("127.0.0.1", port)) == 0
            
        if not is_running:
            try:
                # Start uvicorn as a background subprocess
                subprocess.Popen(
                    [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                # Give it a moment to boot
                time.sleep(2)
            except Exception as e:
                st.error(f"Error auto-starting backend: {e}")

# Run startup check
start_backend()

# Setup page layout
st.set_page_config(
    page_title="AskFirst - AI Chat App",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium custom CSS styling
custom_css = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');

/* Apply font across app */
html, body, [class*="css"], .stApp {
    font-family: 'Plus Jakarta Sans', 'Outfit', sans-serif;
    background-color: #0b0f19;
    color: #e2e8f0;
}

/* Custom sidebar styling */
[data-testid="stSidebar"] {
    background-color: #0f172a;
    border-right: 1px solid #1e293b;
    padding-top: 1rem;
}

/* Sidebar title gradient */
.sidebar-logo {
    font-family: 'Outfit', sans-serif;
    background: linear-gradient(135deg, #38bdf8, #818cf8);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 2.2rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
    text-align: center;
    letter-spacing: -0.05em;
}

.sidebar-subtitle {
    font-size: 0.85rem;
    color: #64748b;
    text-align: center;
    margin-bottom: 2rem;
    font-weight: 500;
}

/* Section headings */
.section-header {
    font-family: 'Outfit', sans-serif;
    color: #94a3b8;
    font-size: 0.8rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-top: 1.5rem;
    margin-bottom: 0.75rem;
    padding-bottom: 0.25rem;
    border-bottom: 1px solid #1e293b;
}

/* Glassmorphic boxes for memory facts */
.memory-card {
    background: rgba(30, 41, 59, 0.4);
    border: 1px solid rgba(148, 163, 184, 0.1);
    border-radius: 8px;
    padding: 0.6rem 0.8rem;
    margin-bottom: 0.5rem;
    font-size: 0.85rem;
    color: #cbd5e1;
    display: flex;
    justify-content: space-between;
    align-items: center;
    transition: all 0.2s ease-in-out;
}
.memory-card:hover {
    background: rgba(30, 41, 59, 0.75);
    border-color: rgba(56, 189, 248, 0.3);
}

/* Clear Memory & New Chat buttons styling */
.stButton>button {
    width: 100%;
    border-radius: 8px;
    font-weight: 600;
    transition: all 0.25s ease;
}

/* Primary buttons (New Chat) */
.stButton>button[kind="primary"] {
    background: linear-gradient(135deg, #2563eb, #3b82f6);
    border: none;
    color: white;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.2);
}
.stButton>button[kind="primary"]:hover {
    background: linear-gradient(135deg, #1d4ed8, #2563eb);
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35);
}

/* Chat bubble styling overrides */
div[data-testid="stChatMessage"] {
    background-color: #111827 !important;
    border: 1px solid #1f2937 !important;
    border-radius: 12px !important;
    padding: 1rem !important;
    margin-bottom: 1rem !important;
}

/* Highlight assistant messages slightly */
div[data-testid="stChatMessage"]:nth-child(even) {
    background-color: #1e293b !important;
    border-color: #334155 !important;
}

/* Custom styled scrollbars */
::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
::-webkit-scrollbar-track {
    background: #0b0f19;
}
::-webkit-scrollbar-thumb {
    background: #1e293b;
    border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
    background: #334155;
}

/* Welcome Landing screen styling */
.welcome-container {
    text-align: center;
    padding: 5rem 2rem;
    max-width: 800px;
    margin: 0 auto;
}
.welcome-title {
    font-family: 'Outfit', sans-serif;
    font-size: 3rem;
    font-weight: 700;
    background: linear-gradient(135deg, #60a5fa, #a78bfa);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 1rem;
    letter-spacing: -0.03em;
}
.welcome-subtitle {
    font-size: 1.2rem;
    color: #94a3b8;
    margin-bottom: 3rem;
}
.feature-card {
    background: rgba(30, 41, 59, 0.3);
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 1.5rem;
    text-align: left;
    height: 100%;
}
.feature-icon {
    font-size: 1.5rem;
    margin-bottom: 0.5rem;
}
.feature-title {
    font-size: 1rem;
    font-weight: 600;
    color: #f1f5f9;
    margin-bottom: 0.5rem;
}
.feature-desc {
    font-size: 0.85rem;
    color: #64748b;
}
</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)


# --- API Helper Functions ---

def api_get_threads():
    try:
        response = requests.get(f"{FASTAPI_URL}/api/threads")
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        st.error(f"Failed to connect to backend: {e}")
    return []

def api_create_thread():
    try:
        response = requests.post(f"{FASTAPI_URL}/api/threads", json={"title": "New Chat"})
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        st.error(f"Failed to create thread: {e}")
    return None

def api_delete_thread(thread_id):
    try:
        requests.delete(f"{FASTAPI_URL}/api/threads/{thread_id}")
    except Exception as e:
        st.error(f"Failed to delete thread: {e}")

def api_get_messages(thread_id):
    try:
        response = requests.get(f"{FASTAPI_URL}/api/threads/{thread_id}/messages")
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        st.error(f"Failed to fetch messages: {e}")
    return []

def api_send_message_stream(thread_id, content):
    try:
        response = requests.post(
            f"{FASTAPI_URL}/api/threads/{thread_id}/messages", 
            json={"content": content}, 
            stream=True
        )
        if response.status_code == 200:
            for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                if chunk:
                    yield chunk
        else:
            yield f"\n\n*Error: API returned status code {response.status_code}*"
    except Exception as e:
        yield f"\n\n*Connection Error: {e}*"

def api_get_memories():
    try:
        response = requests.get(f"{FASTAPI_URL}/api/memories")
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        pass
    return []

def api_delete_memory(fact_id):
    try:
        requests.delete(f"{FASTAPI_URL}/api/memories/{fact_id}")
    except Exception as e:
        st.error(f"Failed to delete fact: {e}")

def api_clear_memories():
    try:
        requests.post(f"{FASTAPI_URL}/api/memories/clear")
    except Exception as e:
        st.error(f"Failed to clear memories: {e}")


# --- Sidebar UI ---

st.sidebar.markdown('<div class="sidebar-logo">AskFirst</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-subtitle">Mini AI Chat + Universal Memory</div>', unsafe_allow_html=True)

# Threads Section
st.sidebar.markdown('<div class="section-header">Conversations</div>', unsafe_allow_html=True)

# Create Thread Button
if st.sidebar.button("➕ New Chat", type="primary"):
    new_thread = api_create_thread()
    if new_thread:
        st.session_state.active_thread_id = new_thread["id"]
        st.rerun()

# Load threads
threads = api_get_threads()
active_thread_found = False

# Setup active thread session state if not set
if "active_thread_id" not in st.session_state and threads:
    st.session_state.active_thread_id = threads[0]["id"]
elif "active_thread_id" not in st.session_state:
    st.session_state.active_thread_id = None

# Thread Selection Buttons
for thread in threads:
    thread_id = thread["id"]
    is_active = (st.session_state.active_thread_id == thread_id)
    if is_active:
        active_thread_found = True
        
    # Beautiful list layout with dynamic active color
    cols = st.sidebar.columns([8, 2])
    
    # Styled text indicator
    btn_label = f"💬  {thread['title']}"
    if is_active:
        btn_label = f"✨  {thread['title']}"
        
    if cols[0].button(btn_label, key=f"thread_select_{thread_id}", use_container_width=True):
        st.session_state.active_thread_id = thread_id
        st.rerun()
        
    # Delete Button
    if cols[1].button("🗑️", key=f"thread_del_{thread_id}"):
        api_delete_thread(thread_id)
        if st.session_state.active_thread_id == thread_id:
            st.session_state.active_thread_id = None
        st.rerun()

# Reset active_thread_id if deleted outside
if not active_thread_found and threads:
    st.session_state.active_thread_id = threads[0]["id"]
elif not threads:
    st.session_state.active_thread_id = None


# Universal Memory Section
st.sidebar.markdown('<div class="section-header">Universal Memory</div>', unsafe_allow_html=True)
st.sidebar.markdown(
    "<div style='font-size:0.75rem; color:#64748b; margin-bottom: 0.75rem;'>"
    "Key facts extracted from your messages across all threads. The AI remembers these even when you start a new conversation."
    "</div>", 
    unsafe_allow_html=True
)

memories = api_get_memories()

if memories:
    for mem in memories:
        # Mini card with delete button
        col1, col2 = st.sidebar.columns([8, 2])
        col1.markdown(f"<div style='font-size:0.8rem; color:#e2e8f0;'>• {mem['fact']}</div>", unsafe_allow_html=True)
        if col2.button("❌", key=f"del_mem_{mem['id']}", help="Forget this fact"):
            api_delete_memory(mem['id'])
            st.rerun()
            
    st.sidebar.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
    if st.sidebar.button("🧹 Clear Universal Memory", key="clear_memories"):
        api_clear_memories()
        st.rerun()
else:
    st.sidebar.markdown(
        "<div style='font-size:0.8rem; font-style:italic; color:#475569; text-align:center; padding: 1rem 0;'>"
        "No facts remembered yet.<br>Share personal preferences/names in your chats!"
        "</div>", 
        unsafe_allow_html=True
    )


# --- Main Chat Area ---

active_id = st.session_state.active_thread_id

if active_id:
    # Get active thread details
    current_thread = next((t for t in threads if t["id"] == active_id), None)
    thread_title = current_thread["title"] if current_thread else "Chat"
    
    st.markdown(f"<h2 style='font-family: Outfit; font-weight:700;'>{thread_title}</h2>", unsafe_allow_html=True)
    
    # Load messages
    messages = api_get_messages(active_id)
    
    # Render messages
    for msg in messages:
        role = "user" if msg["role"] == "user" else "assistant"
        avatar = "👤" if role == "user" else "🤖"
        with st.chat_message(role, avatar=avatar):
            st.markdown(msg["content"])
            
    # Chat Input
    if prompt := st.chat_input("Message AskFirst..."):
        # Display user message immediately
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)
            
        # Stream response
        with st.chat_message("assistant", avatar="🤖"):
            response_container = st.empty()
            
            # Call API stream
            stream = api_send_message_stream(active_id, prompt)
            assistant_response = st.write_stream(stream)
            
        # Reload thread list and messages to update titles, memories in sidebar
        st.rerun()

else:
    # Landing Page if no threads exist
    st.markdown(
        """
        <div class="welcome-container">
            <div class="welcome-title">Welcome to AskFirst</div>
            <div class="welcome-subtitle">A mini AI assistant leveraging SQLite databases and state-of-the-art Universal Memory</div>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    # Feature grid
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">🤖</div>
                <div class="feature-title">AI Integration</div>
                <div class="feature-desc">Powered by modern large language models like Google Gemini and OpenAI GPT. Supports smooth streaming responses.</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        
    with col2:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">📁</div>
                <div class="feature-title">Multi-Thread Conversations</div>
                <div class="feature-desc">Create multiple independent chat histories. The backend generates titles automatically based on your first message.</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        
    with col3:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">🧠</div>
                <div class="feature-title">Universal Memory</div>
                <div class="feature-desc">AI remembers names, preferences, and backgrounds across different chats, persisting facts to SQLite for universal access.</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        
    st.markdown("<div style='margin-top: 3rem; text-align:center;'></div>", unsafe_allow_html=True)
    
    # Large start chat button in middle
    left_spacer, center_btn, right_spacer = st.columns([4, 4, 4])
    with center_btn:
        if st.button("🚀 Start a New Conversation", type="primary", key="start_from_landing"):
            new_thread = api_create_thread()
            if new_thread:
                st.session_state.active_thread_id = new_thread["id"]
                st.rerun()
