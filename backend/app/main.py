import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.core.config import settings, validate_production_settings
from app.database.session import Base, engine, ensure_sqlite_compatibility
from app.models import records
from app.routers.platform import router

logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
validate_production_settings()
Base.metadata.create_all(bind=engine)
ensure_sqlite_compatibility()
app=FastAPI(title='MentorSpeak AI API',version='1.0.0')
cors_origins=[x.strip().rstrip('/') for x in settings.cors_origins.split(',') if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=cors_origins,allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
app.include_router(router)

@app.middleware('http')
async def limit_transcription_upload(request,call_next):
    if request.url.path in {'/speech/transcribe','/api/voice/transcribe'}:
        length=request.headers.get('content-length')
        if length and int(length)>11*1024*1024:
            return JSONResponse(status_code=413,content={"detail":"Audio must be smaller than 10 MB."})
    return await call_next(request)

@app.get('/health')
@app.get('/api/health')
def health():
    try:
        with engine.connect() as connection: connection.execute(text('select 1'))
        return {"status":"ok","database":"connected"}
    except Exception as exc:
        logging.getLogger(__name__).exception('Database health check failed')
        from fastapi import HTTPException
        raise HTTPException(status_code=503,detail='Database unavailable.') from exc
