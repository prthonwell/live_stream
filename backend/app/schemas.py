"""Pydantic 请求/响应模型（用户、房间、推流、播放等）。"""

from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResult(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: Optional[T] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserPublic(BaseModel):
    id: str
    username: str
    displayName: Optional[str] = None
    role: str
    avatar: Optional[str] = None
    avatarUrl: str = "/api/avatars/default.svg"
    allowedIps: list[str] = Field(default_factory=list)
    canPublish: bool = False
    enabled: bool
    createdAt: str
    updatedAt: str


class UserBrief(BaseModel):
    id: str
    username: str
    displayName: Optional[str] = None
    role: str
    avatar: Optional[str] = None
    avatarUrl: str = "/api/avatars/default.svg"
    canPublish: bool = False


class LoginData(BaseModel):
    accessToken: str
    tokenType: str = "Bearer"
    expiresIn: int
    user: UserBrief


class UserCreate(BaseModel):
    username: str
    password: str
    displayName: Optional[str] = None
    role: str = "user"
    allowedIps: list[str] = Field(default_factory=list)
    canPublish: bool = False
    enabled: bool = True


class UserUpdate(BaseModel):
    password: Optional[str] = None
    displayName: Optional[str] = None
    role: Optional[str] = None
    allowedIps: Optional[list[str]] = None
    canPublish: Optional[bool] = None
    enabled: Optional[bool] = None


class SelfProfileUpdate(BaseModel):
    username: Optional[str] = None
    displayName: Optional[str] = None
    password: Optional[str] = None


class StreamCreate(BaseModel):
    name: Optional[str] = None


class StreamUpdate(BaseModel):
    name: Optional[str] = None
    publishStreamId: Optional[str] = None
    playPassword: Optional[str] = None
    enabled: Optional[bool] = None


class PublishStreamCreate(BaseModel):
    name: Optional[str] = None
    publishIp: str
    streamKey: str
    resolution: str = "1080p60"
    bitrateKbps: int = 6000
    ingestUrl: Optional[str] = None
    ownerUserId: Optional[str] = None  # admin only


class PublishStreamUpdate(BaseModel):
    name: Optional[str] = None
    publishIp: Optional[str] = None
    streamKey: Optional[str] = None
    resolution: Optional[str] = None
    bitrateKbps: Optional[int] = None
    ingestUrl: Optional[str] = None
    ownerUserId: Optional[str] = None  # admin only


class PlayRequest(BaseModel):
    playPassword: str


class PlayRefreshRequest(BaseModel):
    playSessionToken: str


class ChatSendRequest(BaseModel):
    playSessionToken: str
    text: str


class PlayInfo(BaseModel):
    streamId: str
    name: str
    protocol: str = "hls"
    playUrl: Optional[str] = None
    expiresAt: Optional[str] = None
    expiresIn: int = 0
    refreshAfter: int = 0
    status: str
    playSessionToken: str
