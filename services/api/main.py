import json
import logging
import os
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import Error as DatabaseError
from psycopg import OperationalError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from p03 import webdav_admin
from p03.config import Principal, Settings
from p03.db import connect
from p03.deletion import queue_deletion, read_deletion_job
from p03.documents import list_documents
from p03.intake import (
    MAX_UPLOAD_BYTES,
    SOURCE_KEY,
    UTC_TIMESTAMP,
    IntakeError,
    parse_upload,
)
from p03.jobs import queue, read_job, recent_failed_ingestions
from p03.source_origin import KIND_BY_ORIGIN, SourceOrigin
from p04 import document_summary, embeddings, gemini
from p04.backfill import storage_ready
from p04.conversations import append_turn, get_conversation, list_conversations
from p04.evidence import ranked_ids, resolve
from p04.model_questions import GeminiModel, GroqModel, LocalModel, answer_with_model
from p04.questions import answer
from p06.graph import list_entities, neighborhood
from p06.related_work import list_related_work
from p07a.impact import analyze
from p08a.issues import list_issues, review_issue, visible_issues

app = FastAPI(title="Aignite API", version="0.1.0")
LOGGER = logging.getLogger(__name__)
ERRORS = {
    400: ("invalid_request", "The request is malformed."),
    401: ("unauthenticated", "A valid session is required."),
    403: ("forbidden", "This action is unavailable to your session."),
    404: ("not_found", "The requested resource was not found."),
    409: ("conflict", "The resource state changed. Refresh and try again."),
    413: ("too_large", "The upload exceeds the file size limit."),
    415: ("unsupported_format", "The upload format is unsupported."),
    422: ("unprocessable", "Check the request fields and try again."),
    500: ("internal_error", "The request could not be completed."),
    503: ("unavailable", "The service is temporarily unavailable."),
}


def error_response(status: int) -> JSONResponse:
    code, message = ERRORS[status]
    return JSONResponse(
        {"code": code, "message": message, "request_id": uuid4().hex, "details": []},
        status_code=status,
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


@app.exception_handler(IntakeError)
async def handle_intake_error(_: Request, error: IntakeError) -> JSONResponse:
    return error_response(error.status)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _: Request, __: RequestValidationError
) -> JSONResponse:
    return error_response(422)


@app.exception_handler(DatabaseError)
@app.exception_handler(OSError)
async def handle_storage_error(_: Request, error: Exception) -> JSONResponse:
    LOGGER.error("API storage failure (%s)", type(error).__name__)
    return error_response(
        503 if isinstance(error, (OperationalError, OSError)) else 500
    )


def session(request: Request, settings: Settings) -> Principal:
    auth = request.headers.getlist("authorization")
    if len(auth) != 1:
        raise IntakeError(401)
    scheme, _, credential = auth[0].partition(" ")
    if (
        scheme.lower() != "bearer"
        or not credential
        or any(char.isspace() for char in credential)
    ):
        raise IntakeError(401)
    principal = settings.authenticate(credential)
    if principal is None:
        raise IntakeError(401)
    return principal


async def _bounded_multipart(request: Request) -> AsyncIterator[bytes]:
    # Bound the entire stream before the parser can allocate or spool file parts.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_UPLOAD_BYTES + 16 * 1024:
            raise IntakeError(413)
        body.extend(chunk)
    yield bytes(body)
    yield b""


@app.post("/v1/ingestions", status_code=202, operation_id="createIngestion")
async def create_ingestion(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    if not principal.can_ingest:
        raise IntakeError(403)
    if (
        request.headers.get("content-type", "").split(";", 1)[0].lower().strip()
        != "multipart/form-data"
    ):
        raise IntakeError(400)
    try:
        form = await MultiPartParser(
            request.headers,
            _bounded_multipart(request),
            max_files=1,
            max_fields=2,
            max_part_size=4096,
        ).parse()
    except (MultiPartException, MultipartParseError):
        raise IntakeError(400) from None

    try:
        if len(form.multi_items()) != len(form) or not set(form) <= {
            "format",
            "file",
            "source_key",
        }:
            raise IntakeError(422)
        format = form.get("format")
        upload = form.get("file")
        source_key = form.get("source_key")
        if (
            not isinstance(format, str)
            or not isinstance(upload, UploadFile)
            or (source_key is not None and not isinstance(source_key, str))
        ):
            raise IntakeError(422)
        raw = await upload.read(MAX_UPLOAD_BYTES + 1)
        sources, rejections = await run_in_threadpool(
            parse_upload, format, source_key, raw
        )
    finally:
        await form.close()
    job_id = await run_in_threadpool(queue, settings, principal, sources, rejections)
    return {"job_id": str(job_id), "rejected_sources": rejections}


@app.get("/v1/workspace-summary", operation_id="getWorkspaceSummary")
def get_workspace_summary(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    counts = dict.fromkeys(("conflict", "freshness", "edge_review", "ownership_gap"), 0)
    for issue in visible_issues(settings, principal):
        if issue["review_status"] == "open" and issue["kind"] in counts:
            counts[issue["kind"]] += 1
    return {
        "open_findings": counts,
        "failed_ingestions": recent_failed_ingestions(settings, principal),
    }


@app.get("/v1/jobs/{id}", operation_id="getJob")
def get_job(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)

    if not SOURCE_KEY.fullmatch(id):
        raise IntakeError(422)
    try:
        job_id = UUID(id)
    except ValueError:
        raise IntakeError(404) from None
    if str(job_id) != id:
        raise IntakeError(404)
    deletion_job = read_deletion_job(settings, principal, job_id)
    if deletion_job is not None:
        return deletion_job
    job = read_job(settings, principal, job_id)
    if job is None:
        raise IntakeError(404)
    return job


@app.get("/v1/documents", operation_id="listDocuments")
def get_documents(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: Annotated[UUID | None, Query()] = None,
) -> dict:
    settings = Settings.from_env()
    return list_documents(settings, session(request, settings), limit, cursor)


@app.delete("/v1/documents/{id}", status_code=202, operation_id="deleteDocument")
def delete_document(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    if not SOURCE_KEY.fullmatch(id):
        raise IntakeError(422)
    try:
        document_id = UUID(id)
    except ValueError:
        raise IntakeError(404) from None
    if str(document_id) != id:
        raise IntakeError(404)
    job_id = queue_deletion(settings, principal, document_id)
    return {"job_id": str(job_id)}


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=10, ge=1, le=20)
    origin: SourceOrigin | None = None

    @field_validator("origin")
    @classmethod
    def reject_null_origin(cls, origin: SourceOrigin | None) -> SourceOrigin:
        if origin is None:
            raise ValueError("Omit origin to search across all origins")
        return origin


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    question: str = Field(min_length=1, max_length=1000)


async def read_json[Model: BaseModel](request: Request, schema: type[Model]) -> Model:
    if (
        request.headers.get("content-type", "").split(";", 1)[0].lower().strip()
        != "application/json"
    ):
        raise IntakeError(400)
    body = bytearray()
    async for chunk in request.stream():
        if len(chunk) + len(body) > 16 * 1024:
            raise IntakeError(422)
        body.extend(chunk)
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise IntakeError(400) from None
    try:
        return schema.model_validate(payload)
    except ValidationError:
        raise IntakeError(422) from None


class AiEnablement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool


class AiKeyInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    label: str = Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")
    project_number: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    key: str = Field(repr=False, max_length=2048, pattern=r"^AQ\.[A-Za-z0-9._-]+$")
    paid_confirmed: Literal[True]

    @field_validator("paid_confirmed", mode="before")
    @classmethod
    def confirm_paid(cls, value: object) -> bool:
        if value is not True:
            raise ValueError("Paid Gemini access must be confirmed")
        return True


class AiProbe(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version_id: str = Field(min_length=36, max_length=36)


def _resource_uuid(value: str, error_status: int = 404) -> UUID:
    try:
        parsed = UUID(value)
    except ValueError:
        raise IntakeError(error_status) from None
    if str(parsed) != value:
        raise IntakeError(error_status)
    return parsed


def ai_provider_status(result: dict) -> dict:
    return {
        **result,
        "groq_available": GroqModel.for_workspace() is not None,
        "gemini_deployment_available": bool(
            gemini.Configuration.from_env() and gemini.deployment_keys()
        ),
    }


@app.get("/v1/ai/status", operation_id="getAiStatus")
def get_ai_status(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    if GroqModel.for_workspace():
        route = "groq"
    elif gemini.Pool.for_workspace(settings, principal):
        route = "gemini"
    elif gemini.is_owner(principal):
        route = "rule_based"
    else:
        try:
            model = LocalModel.from_env()
            route = (
                "experimental_groq"
                if isinstance(model, GroqModel)
                else "ollama"
                if model
                else "rule_based"
            )
        except IntakeError:
            route = "unavailable"

    if not settings.semantic_enabled or not settings.embedding_model_path:
        semantic = "not_configured"
    else:
        try:
            with connect(settings) as conn:
                ready = storage_ready(conn)
            semantic = (
                "ready"
                if ready and embeddings.get_embedder(settings)
                else "unavailable"
            )
        except (DatabaseError, OSError, RuntimeError, ValueError):
            semantic = "unavailable"
    return {"answer_route": route, "semantic_search": semantic}


@app.get("/v1/ai/settings", operation_id="getAiSettings")
def get_ai_settings(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    if not gemini.is_owner(principal):
        result = ai_provider_status({"available": False, "enabled": False, "keys": []})
        if not result["groq_available"] and not result["gemini_deployment_available"]:
            raise IntakeError(403)
        return result
    return ai_provider_status(gemini.status(settings, principal))


@app.post("/v1/ai/settings", operation_id="updateAiSettings")
async def update_ai_settings(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    gemini.require_owner(principal)
    params = await read_json(request, AiEnablement)
    result = await run_in_threadpool(
        gemini.set_enabled, settings, principal, params.enabled
    )
    return ai_provider_status(result)


@app.post("/v1/ai/keys", status_code=201, operation_id="addAiKey")
async def add_ai_key(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    gemini.require_owner(principal)
    params = await read_json(request, AiKeyInput)
    result = await run_in_threadpool(
        gemini.add_key,
        settings,
        principal,
        params.label,
        params.project_number,
        params.key,
    )
    return ai_provider_status(result)


@app.post("/v1/ai/keys/{id}/test", operation_id="testAiKey")
async def test_ai_key(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    gemini.require_owner(principal)
    await read_json(request, AiProbe)
    result = await run_in_threadpool(
        gemini.test_key, settings, principal, _resource_uuid(id)
    )
    return ai_provider_status(result)


@app.delete("/v1/ai/keys/{id}", operation_id="removeAiKey")
def remove_ai_key(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    gemini.require_owner(principal)
    return ai_provider_status(
        gemini.remove_key(settings, principal, _resource_uuid(id))
    )


@app.post("/v1/documents/{id}/summary", operation_id="summarizeDocument")
async def summarize_document(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    params = await read_json(request, SummaryRequest)
    return await run_in_threadpool(
        document_summary.summarize,
        settings,
        principal,
        _resource_uuid(id),
        _resource_uuid(params.version_id, 422),
    )


class WebDAVCredential(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    user: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=1, max_length=512, repr=False)


class WebDAVConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    collection: str = Field(min_length=1, max_length=1024)
    inventory: WebDAVCredential = Field(repr=False)
    reader: WebDAVCredential = Field(repr=False)
    support_reader: WebDAVCredential | None = Field(default=None, repr=False)


class WebDAVRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    operation: Literal["test", "sync"]


@app.get("/v1/connectors/webdav", operation_id="getWebDAVConnector")
def webdav_status(request: Request) -> dict:
    settings = Settings.from_env()
    return webdav_admin.status(settings, session(request, settings))


@app.post("/v1/connectors/webdav", operation_id="saveWebDAVConnector")
async def webdav_save(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    config = await read_json(request, WebDAVConfiguration)
    credentials = config.model_dump(exclude={"collection"})
    return await run_in_threadpool(
        webdav_admin.save, settings, principal, config.collection, credentials
    )


@app.post("/v1/connectors/webdav/runs", status_code=202, operation_id="queueWebDAVRun")
async def webdav_run(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    params = await read_json(request, WebDAVRunRequest)
    return await run_in_threadpool(
        webdav_admin.queue_run, settings, principal, params.operation
    )


@app.post("/v1/search", operation_id="searchSources")
async def search(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    params = await read_json(request, SearchRequest)
    origin_kind = KIND_BY_ORIGIN[params.origin] if params.origin is not None else None
    ids = await run_in_threadpool(
        ranked_ids,
        settings,
        principal,
        params.query,
        40,
        origin_kind=origin_kind,
        focus_search=os.getenv("AIGNITE_EXPERIMENT_SEARCH_FOCUS") == "1",
    )
    passages = await run_in_threadpool(
        resolve, settings, principal, ids, origin_kind=origin_kind
    )
    return {
        "hits": [
            {"rank": index, "evidence": passage.evidence()}
            for index, passage in enumerate(passages[: params.limit], start=1)
        ],
    }


def label_model_answer(result: dict, method: str) -> dict:
    if result.pop("_model_not_invoked", False):
        return result
    return {**result, "answer_method": method}


def grounded_answer(settings: Settings, principal: Principal, question: str) -> dict:
    groq = GroqModel.for_workspace()
    if groq:
        try:
            with gemini.reserve_groq(principal.workspace):
                result = answer_with_model(settings, principal, question, groq)
            return label_model_answer(result, "groq")
        except gemini.Unavailable:
            pass
        except IntakeError as error:
            if error.status != 503:
                raise

    if pool := gemini.Pool.for_workspace(settings, principal):
        try:
            result = answer_with_model(settings, principal, question, GeminiModel(pool))
            if pool.still_enabled():
                return label_model_answer(result, "gemini")
        except gemini.Unavailable:
            pass
        return {
            **answer(settings, principal, question),
            "answer_method": "local_fallback",
        }
    if groq:
        return {
            **answer(settings, principal, question),
            "answer_method": "local_fallback",
        }
    if not gemini.is_owner(principal) and (model := LocalModel.from_env()):
        result = answer_with_model(settings, principal, question, model)
        return label_model_answer(
            result, "experimental_groq" if isinstance(model, GroqModel) else "ollama"
        )
    return {**answer(settings, principal, question), "answer_method": "rule_based"}


@app.post("/v1/questions", operation_id="answerQuestion")
async def ask(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    params = await read_json(request, QuestionRequest)
    return await run_in_threadpool(
        grounded_answer, settings, principal, params.question
    )


@app.get("/v1/conversations", operation_id="listConversations")
def conversations(
    request: Request, offset: Annotated[int, Query(ge=0, le=10000)] = 0
) -> dict:
    settings = Settings.from_env()
    return list_conversations(settings, session(request, settings), offset)


@app.get("/v1/conversations/{id}", operation_id="getConversation")
def conversation(id: UUID, request: Request) -> dict:
    settings = Settings.from_env()
    return get_conversation(settings, session(request, settings), id)


async def ask_in_conversation(request: Request, id: UUID | None) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    params = await read_json(request, QuestionRequest)
    return await run_in_threadpool(
        append_turn,
        settings,
        principal,
        params.question,
        lambda question: grounded_answer(settings, principal, question),
        id,
    )


@app.post("/v1/conversations", status_code=201, operation_id="createConversation")
async def create_conversation(request: Request) -> dict:
    return await ask_in_conversation(request, None)


@app.post("/v1/conversations/{id}/turns", operation_id="appendConversationTurn")
async def add_conversation_turn(id: UUID, request: Request) -> dict:
    return await ask_in_conversation(request, id)


@app.get("/v1/evidence/{id}", operation_id="getEvidence")
def get_evidence(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    if not SOURCE_KEY.fullmatch(id):
        raise IntakeError(422)
    try:
        chunk_id = UUID(hex=id.removeprefix("ev_"))
    except ValueError:
        raise IntakeError(404) from None
    if id != f"ev_{chunk_id.hex}":
        raise IntakeError(404)
    passages = resolve(settings, principal, [chunk_id])
    if not passages:
        raise IntakeError(404)
    return passages[0].evidence()


def graph_session(request: Request) -> Principal:
    return session(request, Settings.from_env())


@app.get("/v1/entities", operation_id="listEntities")
def entities(
    principal: Annotated[Principal, Depends(graph_session)],
    query: Annotated[str | None, Query(min_length=1, max_length=1000)] = None,
    cursor: Annotated[str | None, Query(min_length=1, max_length=1024)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    return list_entities(Settings.from_env(), principal, query, limit, cursor)


@app.get("/v1/entities/{id}/related-work", operation_id="listRelatedWork")
def entity_related_work(
    id: str,
    principal: Annotated[Principal, Depends(graph_session)],
    cursor: Annotated[str | None, Query(min_length=1, max_length=1024)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    if not SOURCE_KEY.fullmatch(id):
        raise IntakeError(422)
    return list_related_work(Settings.from_env(), principal, id, limit, cursor)


@app.get("/v1/entities/{id}/graph", operation_id="getEntityGraph")
def entity_graph(
    id: str,
    principal: Annotated[Principal, Depends(graph_session)],
    depth: Annotated[int, Query(ge=0, le=3)] = 1,
) -> dict:
    if not SOURCE_KEY.fullmatch(id):
        raise IntakeError(422)
    return neighborhood(Settings.from_env(), principal, id, depth)


class ImpactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    root_entity_id: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$"
    )
    change: str = Field(min_length=1, max_length=1000)
    environment: Literal["production", "staging", "sandbox"]
    as_of: str
    max_depth: int = Field(default=3, ge=1, le=3)

    @field_validator("as_of")
    @classmethod
    def utc_timestamp(cls, value: str) -> str:
        if not UTC_TIMESTAMP.fullmatch(value):
            raise ValueError("Expected a UTC timestamp")
        datetime.fromisoformat(value)
        return value


@app.post("/v1/impact-analyses", operation_id="analyzeImpact")
async def impact(request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    params = await read_json(request, ImpactRequest)
    return await run_in_threadpool(
        analyze,
        settings,
        principal,
        params.root_entity_id,
        params.environment,
        params.as_of,
        params.max_depth,
    )


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    decision: Literal["accept", "reject"]
    reason: str = Field(min_length=1, max_length=1000)


@app.get("/v1/issues", operation_id="listIssues")
def issues(
    request: Request,
    kind: Annotated[
        Literal["conflict", "freshness", "edge_review", "ownership_gap"] | None, Query()
    ] = None,
    status: Annotated[Literal["open", "accepted", "rejected"] | None, Query()] = None,
    cursor: Annotated[str | None, Query(min_length=1, max_length=1024)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    include_ownership_gaps: bool = False,
) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    return list_issues(
        settings,
        principal,
        kind,
        status,
        limit,
        cursor,
        include_ownership_gaps=include_ownership_gaps,
    )


@app.post("/v1/issues/{id}/reviews", status_code=201, operation_id="reviewIssue")
async def review(id: str, request: Request) -> dict:
    settings = Settings.from_env()
    principal = session(request, settings)
    if not SOURCE_KEY.fullmatch(id):
        raise IntakeError(422)
    params = await read_json(request, ReviewRequest)
    return await run_in_threadpool(
        review_issue,
        settings,
        principal,
        id,
        params.decision,
        params.reason,
    )
