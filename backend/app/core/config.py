from pydantic_settings import BaseSettings
class Settings(BaseSettings):
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    DATABASE_URL: str = "sqlite:///./app.db"
    SECRET_KEY: str = "dev-secret-change-me"
    CORS_ORIGINS: str = "*"
    class Config:
        env_file = ".env"
settings = Settings()
