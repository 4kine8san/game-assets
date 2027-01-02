from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

# 画面の MAX_ASSET_VALUE (frontend/src/constants/limits.ts) と同じ値にする
MAX_ASSET_VALUE = 2_000_000_000


class PhotoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    url: str
    thumb_url: str | None = None
    sort_order: int


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    asset_category: str
    hardware: str | None = None
    maker: str | None = None
    genre: str | None = None
    edition: str | None = None
    official_url: str | None = None
    release_year: str | None = None
    condition: str | None = None
    ownership_status: str = "holding"
    asset_value: int | None = None
    tags: str | None = None
    description: str | None = None
    thumbnail_url: str | None = None
    photos: list[PhotoResponse] = []
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PhotoRotateRequest(BaseModel):
    degrees: int = Field(..., ge=0, le=359)


class AssetUpdate(BaseModel):
    # max_length は models.py のカラム定義 (String(n)) に合わせる。
    # DB より長い値を通すと PostgreSQL で DataError → 500 になるため。
    # min_length は、登録時に空文字を保存できない項目に付ける。
    name: str | None = Field(None, min_length=1, max_length=255)
    asset_category: str | None = Field(None, min_length=1, max_length=20)
    hardware: str | None = Field(None, min_length=1, max_length=50)
    maker: str | None = Field(None, max_length=255)
    genre: str | None = Field(None, max_length=100)
    edition: str | None = Field(None, max_length=100)
    official_url: str | None = Field(None, max_length=500)
    release_year: str | None = Field(None, max_length=10)
    condition: str | None = Field(None, min_length=1, max_length=20)
    ownership_status: str | None = Field(None, min_length=1, max_length=20)
    asset_value: int | None = Field(None, ge=1, le=MAX_ASSET_VALUE)
    tags: str | None = Field(None, max_length=500)
    description: str | None = Field(None, max_length=5000)

    # 省略(変更しない)はできるが、NOT NULL の列を null にはできない。
    # 省略時は既定値の None のまま検証されないので、明示された null だけがここで弾かれる
    @field_validator("name", "asset_category", "ownership_status")
    @classmethod
    def reject_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("null は指定できません")
        return value


class PhotoReorderRequest(BaseModel):
    photo_ids: list[int] = Field(..., max_length=200)


class MasterItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    value: str
    label: str


class AssetListResponse(BaseModel):
    items: list[AssetResponse]
    total: int
    page: int
    limit: int
    total_pages: int
