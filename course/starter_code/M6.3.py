"""M6.3 Load secrets from env vars first, then AWS Secrets Manager (pydantic v2 + pydantic-settings).
pip install fastapi uvicorn boto3 pydantic-settings"""
import json
from contextlib import asynccontextmanager
from functools import lru_cache

import boto3
from botocore.exceptions import ClientError
from fastapi import FastAPI
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")  # local dev only; .env must be in .gitignore
    app_env: str = "local"
    pinecone_api_key: str | None = None
    pricing_api_key: str | None = None


@lru_cache
def get_secret(secret_id: str) -> dict:
    try:
        resp = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)
        return json.loads(resp.get("SecretString") or "{}")
    except ClientError:
        return {}


settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Prefer values injected as env vars (CI, ECS task definition); otherwise read Secrets Manager using the IAM role
    if not settings.pinecone_api_key:
        settings.pinecone_api_key = get_secret("store-assistant/PINECONE").get("PINECONE_API_KEY")
    if not settings.pricing_api_key:
        settings.pricing_api_key = get_secret("store-assistant/PRICING").get("PRICING_API_KEY")
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/secrets-masked")
def secrets_masked():
    mask = lambda s: s[:4] + "-***-" + s[-4:] if s else None
    return {"PINECONE_API_KEY": mask(settings.pinecone_api_key), "PRICING_API_KEY": mask(settings.pricing_api_key)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
