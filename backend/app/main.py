from contextlib import asynccontextmanager
import json
import os
from typing import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import ComparisonSession, ModelResponse, ProviderConfig, get_db, init_db
from app.orchestrator import ProviderTarget, orchestrator
from app.providers.registry import registry
from app.security import decrypt_api_key, encrypt_api_key, mask_api_key


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await init_db()
    yield


app = FastAPI(title="OmniBrain API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ProviderKeyCreate(BaseModel):
    provider_name: str
    api_key: str
    default_model: str


class TargetRequest(BaseModel):
    provider: str
    model: str
    api_key: str | None = None


class CompareRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    targets: list[TargetRequest] = Field(..., min_length=1)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "omnibrain"}


@app.get("/api/providers")
async def get_providers() -> list[dict]:
    return [
        {"name": p.name, "display_name": p.display_name, "models": p.models}
        for p in registry.list_providers()
    ]


@app.post("/api/providers/keys")
async def save_provider_key(
    payload: ProviderKeyCreate,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    try:
        registry.get(payload.provider_name)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    encrypted = encrypt_api_key(payload.api_key)
    stmt = select(ProviderConfig).where(ProviderConfig.provider_name == payload.provider_name)
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        existing.encrypted_api_key = encrypted
        existing.default_model = payload.default_model
        existing.is_active = True
    else:
        db.add(
            ProviderConfig(
                provider_name=payload.provider_name,
                encrypted_api_key=encrypted,
                default_model=payload.default_model,
            )
        )
    await db.commit()
    return {
        "provider_name": payload.provider_name,
        "masked_key": mask_api_key(payload.api_key),
        "status": "saved",
    }


@app.get("/api/providers/keys")
async def list_provider_keys(db: AsyncSession = Depends(get_db)) -> list[dict]:
    rows = (await db.execute(select(ProviderConfig))).scalars().all()
    result = []
    for row in rows:
        raw_key = decrypt_api_key(row.encrypted_api_key)
        result.append(
            {
                "provider_name": row.provider_name,
                "default_model": row.default_model,
                "masked_key": mask_api_key(raw_key),
                "is_active": row.is_active,
            }
        )
    return result


@app.post("/api/compare/stream")
async def compare_stream(
    payload: CompareRequest,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    resolved_targets: list[ProviderTarget] = []
    for target in payload.targets:
        api_key = target.api_key
        if not api_key:
            stmt = select(ProviderConfig).where(ProviderConfig.provider_name == target.provider)
            cfg = (await db.execute(stmt)).scalar_one_or_none()
            if cfg:
                api_key = decrypt_api_key(cfg.encrypted_api_key)
            else:
                env_name = f"{target.provider.upper()}_API_KEY"
                api_key = os.getenv(env_name, "")
        if not api_key:
            raise HTTPException(
                status_code=400,
                detail=f"Missing API key for provider '{target.provider}'",
            )
        resolved_targets.append(
            ProviderTarget(provider=target.provider, model=target.model, api_key=api_key)
        )

    session_record = ComparisonSession(prompt=payload.prompt)
    db.add(session_record)
    await db.flush()
    session_id = session_record.id
    await db.commit()

    async def event_generator() -> AsyncIterator[str]:
        yield f"data: {json.dumps({'event': 'session', 'session_id': session_id})}\n\n"
        async for event in orchestrator.stream_comparison(
            prompt=payload.prompt,
            targets=resolved_targets,
            temperature=payload.temperature,
        ):
            if event["event"] in ("done", "error"):
                db.add(
                    ModelResponse(
                        session_id=session_id,
                        provider=event["provider"],
                        model_name=event["model"],
                        content=event.get("content", event.get("error", "")),
                        latency_ms=event.get("latency_ms", 0.0),
                        token_count=event.get("token_count", 0),
                        status="completed" if event["event"] == "done" else "error",
                    )
                )
                await db.commit()
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/api/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)) -> list[dict]:
    stmt = (
        select(ComparisonSession)
        .options(selectinload(ComparisonSession.responses))
        .order_by(ComparisonSession.created_at.desc())
        .limit(20)
    )
    sessions = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": s.id,
            "prompt": s.prompt,
            "created_at": s.created_at.isoformat(),
            "responses": [
                {
                    "provider": r.provider,
                    "model_name": r.model_name,
                    "content": r.content,
                    "latency_ms": r.latency_ms,
                    "token_count": r.token_count,
                    "status": r.status,
                }
                for r in s.responses
            ],
        }
        for s in sessions
    ]
