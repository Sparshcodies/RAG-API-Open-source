from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    jwt_secret: str = Field("26de00487d90bad38e96d35fc27a061f", alias="JWT_SECRET") 
    jwt_algorithm: str = Field("HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(60, alias="ACCESS_TOKEN_EXPIRE_MINUTES") 
    database_url: str = Field("sqlite+aiosqlite:///./genai_hub.db", alias="DATABASE_URL") 
    upload_dir: str = Field("./uploads", alias="UPLOAD_DIR") 
    cors_origins: str = Field("*", alias="CORS_ORIGINS") 
    embedding_model: str = Field("all-MiniLM-L6-v2", alias="EMBEDING_MODEL")
    class Config: 
        env_file = ".env"
        case_sensitive = True
        
settings = Settings()