# app/core/config/settings.py
import os
import socket
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

class RawEnv(BaseSettings):
    # 애플 스토어
    apple_store_app_id: Optional[int] = None
    apple_store_key_id: Optional[str] = None
    apple_store_issuer_id: Optional[str] = None
    apple_store_key_path: Optional[str] = None

    model_config = SettingsConfigDict(env_file=os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"), env_file_encoding="utf-8")

class Settings:
    def __init__(self):
        self.raw = RawEnv()
        self.env = self._detect_env()
        self.BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
        self.APP_DIR = self.BASE_DIR / "app"
        self.MEDIA_ROOT = self.BASE_DIR / "media"                       
        
    def _detect_env(self) -> str:
        hostname = socket.gethostname().lower()
        if hostname == "homeserver":
            return "prod"
        return "local"

    @property
    def apple_store_app_id(self) -> Optional[str]:
        return self.raw.apple_store_app_id

    @property
    def apple_store_key_id(self) -> Optional[str]:
        return self.raw.apple_store_key_id

    @property
    def apple_store_issuer_id(self) -> Optional[str]:
        return self.raw.apple_store_issuer_id

    @property
    def apple_store_key_path(self) -> Optional[str]:
        return self.raw.apple_store_key_path

# 전역 인스턴스
settings = Settings()

