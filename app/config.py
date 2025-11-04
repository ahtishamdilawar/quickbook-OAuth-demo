from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    INTUIT_CLIENT_ID: str
    INTUIT_CLIENT_SECRET: str
    INTUIT_REDIRECT_URI: str
    INTUIT_ENV: str = "sandbox"  # or 'production'
    APP_SECRET: str = "change-this-secret"
    BASE_URL: str = "http://localhost:8000"
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
