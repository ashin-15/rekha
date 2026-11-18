import logging
from collections.abc import AsyncIterator
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import Error as DatabaseError
from psycopg import OperationalError
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from p03.config import Principal, Settings
from p03.intake import MAX_UPLOAD_BYTES, SOURCE_KEY, IntakeError, parse_upload
from p03.jobs import queue, read_job

app = FastAPI(title="Aignite API", version="0.1.0")
LOGGER = logging.getLogger(__name__)
ERRORS = {
    400: ("invalid_request", "The request is malformed."),
    401: ("unauthenticated", "A valid session is required."),
    403: ("forbidden", "This action is unavailable to your session."),
    404: ("not_found", "The requested resource was not found."),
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
    LOGGER.error("Ingestion storage failure (%s)", type(error).__name__)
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
    job = read_job(settings, principal, job_id)
    if job is None:
        raise IntakeError(404)
    return job
