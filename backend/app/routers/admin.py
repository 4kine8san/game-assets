import os
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..messages import ERR_ADMIN_PASSWORD_NOT_SET, ERR_ADMIN_WRONG_PASSWORD

router = APIRouter()


class PasswordVerifyRequest(BaseModel):
    password: str = Field(..., max_length=200)


@router.post("/api/admin/verify")
def verify_admin(req: PasswordVerifyRequest):
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if not admin_password:
        raise HTTPException(status_code=500, detail=ERR_ADMIN_PASSWORD_NOT_SET)
    # タイミング攻撃を避けるため定数時間比較を使う。
    # 日本語などを含む文字列は比較できず例外になるため、バイト列にして渡す
    if not secrets.compare_digest(req.password.encode(), admin_password.encode()):
        raise HTTPException(status_code=401, detail=ERR_ADMIN_WRONG_PASSWORD)
    return {"ok": True}
