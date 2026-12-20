from fastapi import FastAPI

from app.database.database import Base, engine
from app.routes import health, internal, webhook

# Create all tables (in production, use Alembic migrations)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="BakeBridge WhatsApp Automation API",
    version="1.0.0",
    description="Modular WhatsApp Business Cloud API automation service for BakeBridge.",
)

app.include_router(health.router)
app.include_router(webhook.router)
app.include_router(internal.router)
