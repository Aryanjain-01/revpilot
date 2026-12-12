import sys
import os
import re
import uuid
from functools import lru_cache
from typing import Literal
from fastapi import Depends, FastAPI, Query
from fastapi.responses import JSONResponse
from backend.app.access import require_access
from backend.app.core.routes import router as core_router
from backend.app.masters.routes import router as master_router
from sqlalchemy.exc import IntegrityError, OperationalError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

# Add the parent directory to sys.path so we can import 'agents'
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from agents.demo_analysis import run_demo_analysis
from tools.financial_dashboard import Dashboard, dashboard
from tools.home_intelligence import Briefing, briefing
from tools.data_loader import get_sales_data, data_version, reporting_window
from tools.sales_tools import calculate_sales_by_category
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="LedgerHeart API", dependencies=[Depends(require_access)])

app.include_router(core_router)
app.include_router(master_router)


@app.exception_handler(IntegrityError)
async def integrity_error(_request, _error):
    return JSONResponse(status_code=409, content={"detail": "Change conflicts with existing records or accounting rules"})


@app.exception_handler(OperationalError)
async def unavailable_database(_request, _error):
    return JSONResponse(status_code=503, content={"detail": "Company database unavailable"})


# Build the heavier LLM workflow only when a request uses LLM mode. This keeps
# demo startup quick and avoids importing the model stack when it is not needed.
graph = None


def get_graph():
    global graph
    if graph is None:
        from agents.orchestrator import create_multi_agent_graph
        graph = create_multi_agent_graph()
    return graph

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("LEDGERHEART_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173").split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(FileNotFoundError)
async def missing_records(_request, _exc):
    return JSONResponse(status_code=503, content={"detail": "Business records unavailable"})


class QueryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=3, max_length=1000)
    thread_id: str | None = Field(default=None, min_length=1, max_length=100)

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

def demo_enabled():
    return os.getenv("DEMO_MODE", "").lower() in ("true", "1", "yes")


@app.get("/overview")
def overview():
    sales = get_sales_data()
    dates = sales["order_date"]
    months = sales.groupby(dates.dt.strftime("%Y-%m").rename("month")).agg(
        revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique")
    )
    revenue = float(sales["revenue"].sum())
    profit = float(sales["profit"].sum())
    return {
        "mode": "demo" if demo_enabled() else "live",
        "start_date": dates.min().date().isoformat() if not dates.empty else None,
        "end_date": dates.max().date().isoformat() if not dates.empty else None,
        "revenue": round(revenue, 2),
        "profit": round(profit, 2),
        "margin_pct": round(100 * profit / revenue, 2) if revenue else None,
        "orders": int(sales["order_id"].nunique()),
        "monthly": months.round(2).reset_index().to_dict(orient="records"),
        "categories": [
            {"category": row["category"], "revenue": row["revenue"]}
            for row in sorted(calculate_sales_by_category(), key=lambda row: row["revenue"], reverse=True)
        ],
    }


@app.get("/dashboard", response_model=Dashboard)
def financial_home(year: int = Query(ge=1900, le=2200), quarter: int = Query(0, ge=0, le=4),
                   workspace: Literal["retail-demo"] = "retail-demo"):
    return dashboard(year, quarter)


@app.post("/query", response_model=QueryResponse)
def query_agent(request: QueryRequest):
    if demo_enabled():
        try:
            return QueryResponse(
                synthesis_result=run_demo_analysis(request.question),
                errors={},
                execution_success=True,
            )
        except Exception:
            return QueryResponse(
                synthesis_result="",
                errors={"demo_analysis": "Analysis unavailable"},
                execution_success=False,
            )

    from agents.content_utils import extract_text_content
    from langchain_core.messages import HumanMessage

    inputs = {
        "user_question": request.question,
        "messages": [HumanMessage(content=request.question)]
    }
    
    # This legacy route has no authenticated conversation owner. Isolate each investigation.
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    
    final_state = None
    try:
        for step in get_graph().stream(inputs, config=config, stream_mode="values"):
            final_state = step
            
        synthesis = ""
        errors = {}
        if final_state:
            synthesis = extract_text_content(final_state.get("final_answer", ""))
            errors = {key: "Agent unavailable" for key in final_state.get("agent_errors", {})}
            
        return QueryResponse(
            synthesis_result=synthesis,
            errors=errors,
            execution_success=bool(synthesis)
        )
    except Exception:
        return QueryResponse(
            synthesis_result="",
            errors={"workflow": "Investigation unavailable"},
            execution_success=False
        )


class InvestigationRequest(QueryRequest):
    workspace: Literal["retail-demo"]
    year: int = Field(ge=1900, le=2200)
    quarter: int = Field(ge=0, le=4)
    previous_question: str = Field("", max_length=1000)
    previous_answer: str = Field("", max_length=5000)


class InvestigationResponse(BaseModel):
    answer: str
    evidence: list[str]
    source: str


@app.get("/intelligence", response_model=Briefing)
def home_briefing(year: int = Query(ge=1900, le=2200), quarter: int = Query(0, ge=0, le=4),
                  workspace: Literal["retail-demo"] = "retail-demo"):
    return briefing(workspace, year, quarter)


def investigate(request, packet):
    from langchain_core.messages import HumanMessage
    start, end = packet.period.split(" to ")
    prompt = (f"Read-only LedgerHeart investigation for {request.workspace}, {packet.period}. "
              "Only use evidence from this window. Respond in the language of the current question, "
              "including Hindi or Hinglish. Cite dated tool evidence. Overdue payments cannot be evaluated. "
              f"Dashboard evidence: {packet.model_dump_json()}. "
              f"Prior exchange (context only, verify independently): {request.previous_question} {request.previous_answer}. "
              f"Current question: {request.question}")
    with reporting_window(start, end):
        result = get_graph().invoke({"user_question": prompt, "messages": [HumanMessage(content=prompt)]},
                                    {"configurable": {"thread_id": str(uuid.uuid4())}})
    supported = [c for c in result.get("verification_results", {}).get("verified_claims", [])
                 if c.get("classification") == "SUPPORTED" and c.get("evidence")]
    if not supported or not result.get("final_answer"):
        raise ValueError("Insufficient verified evidence")
    # A verifier may support one claim while synthesis introduces a different figure.
    # Reject new numeric tokens, allowing equivalent Indian grouping and trailing zeros.
    def numeric_values(text):
        from decimal import Decimal
        return {Decimal(token.replace(",", "")) for token in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}

    audited = packet.period + " " + " ".join(c["claim"] + " " + c["evidence"] for c in supported)
    if numeric_values(result["final_answer"]) - numeric_values(audited):
        raise ValueError("Synthesis contains an unaudited figure")
    return InvestigationResponse(answer=result["final_answer"],
                                 evidence=[f"{packet.period} · {c['claim']} — {c['evidence']}" for c in supported],
                                 source="Verified investigation")


@lru_cache(maxsize=32)
def explain_briefing(workspace, year, quarter, version):
    request = InvestigationRequest(workspace=workspace, year=year, quarter=quarter,
                                   question="Summarize performance, risks and opportunities with prioritized recommendations.")
    return investigate(request, briefing(workspace, year, quarter))


@app.post("/intelligence/ask", response_model=InvestigationResponse)
def ask_home(request: InvestigationRequest, explain: bool = False):
    packet = briefing(request.workspace, request.year, request.quarter)
    facts = packet.performance + packet.alerts
    if not facts and not packet.questions:
        return InvestigationResponse(answer="No records are available for this reporting period.", evidence=[packet.period], source="Records")
    if any(term in request.question.casefold() for term in ("overdue", "बकाया")) and not explain:
        return InvestigationResponse(answer="Overdue payments cannot be evaluated without invoice balances and due dates.",
                                     evidence=[packet.period + " · Invoice ledger unavailable."], source="Records")
    if not demo_enabled():
        try:
            if explain:
                return explain_briefing(request.workspace, request.year, request.quarter, data_version())
            return investigate(request, packet)
        except Exception:
            return InvestigationResponse(answer="Model verification unavailable. " + " ".join(f.finding for f in facts),
                                         evidence=[f.evidence for f in facts], source="Dashboard fallback")
    if explain:
        return InvestigationResponse(answer=" ".join(f.finding for f in facts), evidence=[f.evidence for f in facts], source="Records")
    with reporting_window(*packet.period.split(" to ")):
        answer = run_demo_analysis(request.question)
    return InvestigationResponse(answer=answer, evidence=[packet.period + " · Scoped retail demo records."], source="Deterministic analysis")
