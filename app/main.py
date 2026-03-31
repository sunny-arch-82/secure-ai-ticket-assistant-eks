import os
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from bedrock_client import generate_bedrock_response
from dynamodb_client import create_table_if_needed, get_recent_tickets, save_ticket

APP_NAME = os.getenv('APP_NAME', 'secure-ai-ticket-assistant')
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
TABLE_NAME = os.getenv('DYNAMODB_TABLE', 'ai-ticket-history')
MODEL_ID = os.getenv('BEDROCK_MODEL_ID', 'amazon.nova-lite-v1:0')
ENABLE_AUTO_CREATE_TABLE = os.getenv('ENABLE_AUTO_CREATE_TABLE', 'false').lower() == 'true'

app = FastAPI(title=APP_NAME, version='1.0.0')

app.mount('/assets', StaticFiles(directory='frontend'), name='frontend-assets')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


class AskRequest(BaseModel):
    message: str = Field(..., min_length=5, max_length=2000)
    session_id: Optional[str] = None
    category: Optional[str] = Field(default='general', max_length=100)


class AskResponse(BaseModel):
    ticket_id: str
    session_id: str
    category: str
    model_id: str
    response: str
    created_at: str


class TicketRecord(BaseModel):
    ticket_id: str
    session_id: str
    category: str
    user_message: str
    ai_response: str
    created_at: str


@app.on_event('startup')
def startup_event() -> None:
    if ENABLE_AUTO_CREATE_TABLE:
        create_table_if_needed(TABLE_NAME, AWS_REGION)




@app.get('/')
def home() -> FileResponse:
    return FileResponse('frontend/index.html')

@app.get('/health')
def health() -> dict:
    return {
        'status': 'ok',
        'app': APP_NAME,
        'region': AWS_REGION,
        'table': TABLE_NAME,
        'model_id': MODEL_ID,
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


@app.post('/ask', response_model=AskResponse)
def ask_assistant(payload: AskRequest) -> AskResponse:
    session_id = payload.session_id or str(uuid.uuid4())
    ticket_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    prompt = (
        'You are an enterprise support assistant. '\
        'Reply briefly, politely, and professionally. '\
        'If the issue needs human support, clearly say so. '\
        f'Category: {payload.category}. '\
        f'Customer issue: {payload.message}'
    )

    try:
        ai_response = generate_bedrock_response(
            prompt=prompt,
            model_id=MODEL_ID,
            region=AWS_REGION,
        )
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f'Bedrock invocation failed: {exc}') from exc

    item = {
        'ticket_id': ticket_id,
        'session_id': session_id,
        'category': payload.category or 'general',
        'user_message': payload.message,
        'ai_response': ai_response,
        'created_at': created_at,
    }

    try:
        save_ticket(TABLE_NAME, AWS_REGION, item)
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f'DynamoDB write failed: {exc}') from exc

    return AskResponse(
        ticket_id=ticket_id,
        session_id=session_id,
        category=item['category'],
        model_id=MODEL_ID,
        response=ai_response,
        created_at=created_at,
    )


@app.get('/history', response_model=List[TicketRecord])
def history(limit: int = 10) -> List[TicketRecord]:
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail='limit must be between 1 and 100')

    try:
        records = get_recent_tickets(TABLE_NAME, AWS_REGION, limit)
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f'DynamoDB read failed: {exc}') from exc

    return [TicketRecord(**record) for record in records]
