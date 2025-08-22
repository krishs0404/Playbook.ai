from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Dict, Any
import uvicorn

from core.db import init_db
from core.logging import logger
from core.config import settings
from domain.schedules import start_scheduler, stop_scheduler, get_scheduler_status
from api import leagues, lineup, waivers, sync


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Fantasy Football Bot...")
    
    try:
        # Initialize database
        init_db()
        logger.info("Database initialized successfully")
        
        # Start scheduler
        start_scheduler()
        logger.info("Scheduler started successfully")
        
        logger.info("Fantasy Football Bot started successfully")
        
    except Exception as e:
        logger.error(f"Error during startup: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down Fantasy Football Bot...")
    
    try:
        # Stop scheduler
        stop_scheduler()
        logger.info("Scheduler stopped successfully")
        
        logger.info("Fantasy Football Bot shutdown complete")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI app
app = FastAPI(
    title="Fantasy Football Bot",
    description="MVP fantasy football assistant using Sleeper API",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(leagues.router)
app.include_router(lineup.router)
app.include_router(waivers.router)
app.include_router(sync.router)


@app.get("/")
async def root() -> Dict[str, Any]:
    """Root endpoint with basic info."""
    return {
        "message": "Fantasy Football Bot API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check() -> Dict[str, Any]:
    """Health check endpoint."""
    try:
        # Get scheduler status
        scheduler_status = get_scheduler_status()
        
        return {
            "status": "healthy",
            "scheduler": scheduler_status,
            "config": {
                "sleeper_username": settings.SLEEPER_USERNAME,
                "season": settings.SEASON,
                "db_url": settings.DB_URL.split('://')[0] + "://***"  # Hide sensitive info
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=500, detail="Health check failed")


@app.get("/config")
async def get_config() -> Dict[str, Any]:
    """Get current configuration (non-sensitive)."""
    return {
        "sleeper_username": settings.SLEEPER_USERNAME,
        "season": settings.SEASON,
        "log_level": settings.LOG_LEVEL
    }


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level=settings.LOG_LEVEL.lower()
    )
