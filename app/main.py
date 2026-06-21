import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import engine, SessionLocal
from app.services.mock_router import init_mock_router, get_mock_router
from app.services.recording_service import create_recording
from app.models.contract import Contract
from app.models.project import Project

from app.routes import auth as auth_routes
from app.routes import projects as project_routes
from app.routes import contracts as contract_routes
from app.routes import recordings as recording_routes

_mock_router = None
_init_lock = threading.Lock()


def _recording_callback(**kwargs):
    db = SessionLocal()
    try:
        create_recording(db=db, **kwargs)
    except Exception:
        db.rollback()
    finally:
        db.close()


def _load_active_contracts():
    db = SessionLocal()
    try:
        mock_router = get_mock_router()
        active_contracts = db.query(Contract).filter(Contract.is_active == True).all()
        for contract in active_contracts:
            project = db.query(Project).filter(Project.id == contract.project_id).first()
            if project:
                mock_router.register_project(
                    project_slug=project.slug,
                    spec_content=contract.spec_content,
                    spec_format=contract.spec_format,
                )
    except Exception:
        pass
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _mock_router
    with _init_lock:
        _mock_router = init_mock_router(app)
        _mock_router.set_recording_callback(_recording_callback)
        _load_active_contracts()
    yield
    pass


app = FastAPI(
    title=settings.app_name,
    description="API Contract Mock Server - OpenAPI契约托管 + Mock服务",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_routes.router)
app.include_router(project_routes.router)
app.include_router(contract_routes.router)
app.include_router(recording_routes.router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root():
    html_content = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API Contract Mock Server</title>
    <link rel="stylesheet" type="text/css" href="https://unpkg.com/swagger-ui-dist@5.11.0/swagger-ui.css">
    <style>
        body { margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
        .header { padding: 20px 40px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; }
        .header h1 { margin: 0; font-size: 28px; }
        .header p { margin: 8px 0 0 0; opacity: 0.9; }
        .header .links { margin-top: 16px; }
        .header a { color: white; text-decoration: underline; margin-right: 20px; }
        #swagger-ui { max-width: 1200px; margin: 0 auto; padding: 20px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>API Contract Mock Server</h1>
        <p>OpenAPI 契约托管 + Mock 服务 - 前后端协作利器</p>
        <div class="links">
            <a href="/api/docs">Swagger UI (管理API)</a>
            <a href="/api/redoc">ReDoc</a>
            <a href="/api/openapi.json">OpenAPI JSON</a>
        </div>
    </div>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@5.11.0/swagger-ui-bundle.js" crossorigin></script>
    <script src="https://unpkg.com/swagger-ui-dist@5.11.0/swagger-ui-standalone-preset.js" crossorigin></script>
    <script>
        window.onload = function() {
            const ui = SwaggerUIBundle({
                url: "/api/openapi.json",
                dom_id: '#swagger-ui',
                deepLinking: true,
                presets: [
                    SwaggerUIBundle.presets.apis,
                    SwaggerUIStandalonePreset
                ],
                layout: "StandaloneLayout",
                defaultModelsExpandDepth: -1
            });
        };
    </script>
</body>
</html>
    """
    return HTMLResponse(content=html_content)


@app.get("/health", include_in_schema=False)
async def health_check():
    return {"status": "ok", "service": settings.app_name}
