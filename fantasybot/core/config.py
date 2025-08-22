from pydantic_settings import BaseSettings
from typing import Optional
import os
from datetime import datetime


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    SLEEPER_USERNAME: str
    DB_URL: str = "sqlite:///./fantasybot.db"
    SEASON: int = datetime.now().year
    LOG_LEVEL: str = "INFO"
    
    class Config:
        env_file = "test.env"
        case_sensitive = True


# Global settings instance
settings = Settings()
