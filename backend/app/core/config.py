from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MachinePulse Copilot"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./machinepulse.db"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
