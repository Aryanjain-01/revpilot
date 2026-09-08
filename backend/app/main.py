import sys
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Add the parent directory to sys.path so we can import 'agents'
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from agents.orchestrator import create_multi_agent_graph
from agents.content_utils import extract_text_content
from dotenv import load_dotenv

load_dotenv()

from langchain_core.messages import HumanMessage

app = FastAPI(title="RevPilot API")

# Create the graph once globally so memory persists across requests
graph = create_multi_agent_graph()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow frontend requests
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    question: str

class QueryResponse(BaseModel):
    synthesis_result: str
    errors: dict
    execution_success: bool

@app.get("/")
def read_root():
    return {
        "project": "RevPilot",
        "status": "running"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

@app.post("/query", response_model=QueryResponse)
def query_agent(request: QueryRequest):
    inputs = {
        "user_question": request.question,
        "messages": [HumanMessage(content=request.question)]
    }
    
    # LangGraph requires a thread_id to track the memory conversation
    config = {"configurable": {"thread_id": "session_1"}}
    
    final_state = None
    try:
        for step in graph.stream(inputs, config=config, stream_mode="values"):
            final_state = step
            
        synthesis = ""
        errors = {}
        if final_state:
            synthesis = extract_text_content(final_state.get("final_answer", ""))
            errors = final_state.get("agent_errors", {})
            
        return QueryResponse(
            synthesis_result=synthesis,
            errors=errors,
            execution_success=bool(synthesis)
        )
    except Exception as e:
        return QueryResponse(
            synthesis_result="",
            errors={"workflow": str(e)},
            execution_success=False
        )
