"""文件上传接口。文件保存到本地 uploads/，记录落库，PDF 同步提取文本层。"""
from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.deps import CurrentUserId, ensure_session_owner
from ..db.models import FileRecord, FileKind
from ..db.session import get_db
from ..schemas import FileInfo
from ..services.text_extract import extract_text
from ..settings import get_settings

router = APIRouter(prefix="/api/files", tags=["files"])

ALLOWED_SUFFIXES = {".pdf", ".txt", ".md", ".docx", ".csv", ".json"}


@router.post("", response_model=FileInfo, status_code=status.HTTP_201_CREATED)
async def upload_file(
    user_id: CurrentUserId,
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    session_id: int | None = Form(default=None),
) -> FileInfo:
    settings = get_settings()
    settings.ensure_dirs()

    original_name = Path(file.filename or "upload.bin").name
    suffix = Path(original_name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"不支持的文件类型 {suffix}，仅支持：{', '.join(sorted(ALLOWED_SUFFIXES))}")

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"文件超过 {settings.max_upload_mb} MB 限制")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "文件为空")

    if session_id is not None:
        await ensure_session_owner(db, session_id, user_id)

    target_dir = settings.upload_dir / str(user_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    stored_path = target_dir / stored_name
    await file.close()
    stored_path.write_bytes(data)

    text = extract_text(stored_path, original_name)

    record = FileRecord(
        user_id=user_id,
        session_id=session_id,
        original_name=original_name,
        stored_path=str(stored_path),
        file_hash=hashlib.sha256(data).hexdigest(),
        content_type=file.content_type or "",
        size_bytes=len(data),
        kind=FileKind.unknown.value,
        extracted_text=text,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return FileInfo(
        id=record.id,
        original_name=record.original_name,
        size_bytes=record.size_bytes,
        kind=record.kind,
        content_type=record.content_type,
    )
