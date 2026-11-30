import re
import ipaddress
from typing import Literal
from uuid import UUID
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from app.schemas.tags import normalize_tags


class EmailRequest(BaseModel):
    email: EmailStr
    geetest: dict[str, str] = Field(default_factory=dict)

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value):
        return value.lower()


class VerifyRequest(EmailRequest):
    code: str = Field(pattern=r'^\d{6}$')


class PostInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=180)
    summary: str = Field(min_length=1, max_length=500)
    content: str = Field(min_length=1, max_length=200_000)
    category: str | None = Field(default=None, max_length=40)
    category_id: int | None = Field(default=None, gt=0)
    cover_asset_id: UUID | None = None
    status: Literal['draft', 'published'] = 'draft'
    tags: list[str] = Field(default_factory=list, max_length=8)
    is_pinned: bool = Field(default=False, strict=True)

    @field_validator('tags', mode='before')
    @classmethod
    def canonical_tags(cls, value):
        return normalize_tags(value)

    @field_validator('title', 'summary', 'category')
    @classmethod
    def nonblank(cls, value):
        if value is None:
            return value
        if not value.strip():
            raise ValueError('字段不能为空')
        return value.strip()


class PostStatusInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['draft', 'published']


class CategoryInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=40)
    slug: str | None = Field(default=None, max_length=60, pattern=r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
    sort_order: int = Field(default=0, strict=True, ge=-2147483648, le=2147483647)

    @field_validator('name', mode='before')
    @classmethod
    def normalized(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator('slug', mode='before')
    @classmethod
    def normalized_slug(cls, value):
        return (value.strip().lower() or None) if isinstance(value, str) else value


class FooterLink(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=60)
    url: str = Field(min_length=1, max_length=2048)

    @field_validator('name', 'url', mode='before')
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator('url')
    @classmethod
    def safe_url(cls, value):
        if any(ord(char) < 33 or ord(char) == 127 for char in value) or '\\' in value:
            raise ValueError('链接仅支持合法的 HTTP/HTTPS 地址')
        try:
            parsed = urlsplit(value)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('链接仅支持合法的 HTTP/HTTPS 地址')
            parsed.port
            host = parsed.hostname
            try:
                ipaddress.ip_address(host)
            except ValueError:
                labels = host.rstrip('.').encode('idna').decode('ascii').split('.')
                if not all(re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', label) for label in labels):
                    raise ValueError('链接主机名无效')
        except ValueError:
            raise ValueError('链接仅支持合法的 HTTP/HTTPS 地址') from None
        return value


class SiteSettingsInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    site_title: str | None = Field(default=None, max_length=120)
    site_subtitle: str | None = Field(default=None, max_length=300)
    announcement: str | None = Field(default=None, max_length=1000)
    icp_number: str | None = Field(default=None, max_length=100)
    footer_links: list[FooterLink] = Field(default_factory=list, max_length=20)
    about_markdown: str | None = Field(default=None, max_length=200_000)

    @field_validator('site_title', 'site_subtitle', 'announcement', 'icp_number', 'about_markdown', mode='before')
    @classmethod
    def trim_optional(cls, value):
        return (value.strip() or None) if isinstance(value, str) else value


class UploadInput(BaseModel):
    filename: str = Field(min_length=1, max_length=180)
    contentType: Literal['image/jpeg', 'image/png', 'image/webp', 'application/pdf']
    size: int = Field(gt=0, le=10 * 1024 * 1024)


class TrackInput(BaseModel):
    event: Literal['pageview']
    path: str = Field(min_length=1, max_length=500)
    visitorId: str = Field(pattern=r'^[a-zA-Z0-9-]{16,100}$')
    referrer: str | None = Field(default=None, max_length=1000)

    @field_validator('path')
    @classmethod
    def path_only(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc or not value.startswith('/') or value.startswith('//'):
            raise ValueError('仅允许站内路径')
        return parsed.path

    @field_validator('referrer')
    @classmethod
    def origin_only(cls, value):
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in ('https', 'http') or not parsed.hostname:
            return None
        return f'{parsed.scheme}://{parsed.hostname}'


class UserUpdate(BaseModel):
    role: Literal['admin', 'editor', 'viewer']
    is_active: bool


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    nickname: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=300)
    avatar_asset_id: UUID | None = None

    @field_validator('nickname', 'bio', mode='before')
    @classmethod
    def clean_text(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value
