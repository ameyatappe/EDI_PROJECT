import os
import logging
from supabase import create_async_client, AsyncClient

logger = logging.getLogger(__name__)

supabase_client: AsyncClient | None = None

async def init_supabase():
    global supabase_client
    url: str = os.environ.get("SUPABASE_URL", "")
    key: str = os.environ.get("SUPABASE_KEY", "")
    
    if not url or not key:
        logger.warning("SUPABASE_URL or SUPABASE_KEY not found in environment. Supabase client will not be initialized.")
        return
    
    try:
        supabase_client = await create_async_client(url, key)
        logger.info("Supabase async client initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize Supabase client: {e}")

async def log_prediction(payload: dict):
    if not supabase_client:
        logger.error("Supabase client is not initialized. Cannot log prediction.")
        return
    try:
        response = await supabase_client.table("prediction_history").insert(payload).execute()
        logger.info(f"Successfully logged prediction to Supabase: {response}")
    except Exception as e:
        logger.error(f"Failed to log prediction to Supabase: {e}")

async def get_prediction_history(limit: int = 50):
    if not supabase_client:
        logger.error("Supabase client is not initialized.")
        return []
    try:
        response = await supabase_client.table("prediction_history").select("*").order("created_at", desc=True).limit(limit).execute()
        return response.data
    except Exception as e:
        logger.error(f"Failed to fetch history from Supabase: {e}")
        return []
