"""FastAPI 依赖：按 userId 做权限控制。

登录不签发 token，前端登录后保存用户信息，之后所有业务请求都带请求头
``X-User-Id``。后端用它确定当前用户，并在服务层校验数据归属（会话 / 凭证 / 发票）。
"""
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import ChatSession, User
from ..db.session import async_session_factory


async def get_current_user_id(
    x_user_id: Annotated[str | None, Header(alias="X-User-Id")] = None,
) -> int:
    """读取并校验 ``X-User-Id``，返回当前用户 id。"""
    if x_user_id is None or not x_user_id.strip():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "缺少请求头 X-User-Id，请先登录")
    try:
        user_id = int(x_user_id)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "X-User-Id 必须是整数") from None

    async with async_session_factory()() as db:
        user = await db.get(User, user_id)
        if user is None or not user.is_active:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户不存在或已禁用，请重新登录")
    return user_id


async def get_current_user(
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> User:
    """返回当前用户对象（已验证存在且启用）。"""
    async with async_session_factory()() as db:
        user = await db.get(User, user_id)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户不存在")
        # detach，避免在 session 关闭后触发懒加载
        db.expunge(user)
        return user


async def ensure_session_owner(db: AsyncSession, session_id: int, user_id: int) -> ChatSession:
    """加载会话并校验归属：不存在 404，非本人 403。"""
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "会话不存在")
    if session.user_id != user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "无权访问该会话")
    return session


def ensure_owner(obj_user_id: int | None, user_id: int, what: str = "数据") -> None:
    """通用归属校验：对象不属于当前用户则 403。"""
    if obj_user_id != user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"无权访问该{what}")


CurrentUserId = Annotated[int, Depends(get_current_user_id)]
CurrentUser = Annotated[User, Depends(get_current_user)]
