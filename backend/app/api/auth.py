"""认证接口：只校验账号密码，不签发 token。前端保存返回的用户信息，后续请求带 X-User-Id。"""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from ..core.password import verify_password
from ..db.models import User
from ..db.session import async_session_factory
from ..schemas import LoginRequest, LoginResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest) -> LoginResponse:
    async with async_session_factory()() as db:
        user = (
            await db.execute(select(User).where(User.username == req.username))
        ).scalar_one_or_none()
        if user is None or not verify_password(req.password, user.password_hash):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户名或密码错误")
        if not user.is_active:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "账号已禁用")
        return LoginResponse(id=user.id, username=user.username, full_name=user.full_name, role=user.role)
