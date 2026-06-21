import re
import json
import time
from typing import Dict, Any, Optional, List, Callable
from collections import defaultdict

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.routing import Route, Mount

from app.services.mock_generator import (
    generate_mock_response,
    generate_404_response,
    parse_spec,
    extract_paths_from_spec,
)
from app.core.config import settings


class MockRouterManager:
    def __init__(self, app: FastAPI):
        self.app = app
        self._project_specs: Dict[str, Dict[str, Any]] = {}
        self._project_routes: Dict[str, List[Route]] = defaultdict(list)
        self._recording_callback: Optional[Callable] = None

    def set_recording_callback(self, callback: Callable):
        self._recording_callback = callback

    def register_project(self, project_slug: str, spec_content: str, spec_format: str = "json"):
        spec = parse_spec(spec_content, spec_format)
        self._project_specs[project_slug] = spec
        self._rebuild_project_routes(project_slug)

    def unregister_project(self, project_slug: str):
        self._remove_project_routes(project_slug)
        if project_slug in self._project_specs:
            del self._project_specs[project_slug]

    def has_project(self, project_slug: str) -> bool:
        return project_slug in self._project_specs

    def get_project_spec(self, project_slug: str) -> Optional[Dict[str, Any]]:
        return self._project_specs.get(project_slug)

    def get_mock_routes(self, project_slug: str) -> List[Dict[str, str]]:
        spec = self._project_specs.get(project_slug)
        if not spec:
            return []
        return extract_paths_from_spec(spec)

    def _rebuild_project_routes(self, project_slug: str):
        self._remove_project_routes(project_slug)

        spec = self._project_specs.get(project_slug)
        if not spec:
            return

        paths = spec.get("paths", {})
        new_routes: List[Route] = []

        for path_pattern, path_spec in paths.items():
            for method in ["get", "post", "put", "delete", "patch", "options", "head"]:
                if method in path_spec:
                    route_path = f"{settings.mock_base_path}/{project_slug}{path_pattern}"
                    route = self._create_mock_route(
                        project_slug=project_slug,
                        path_pattern=path_pattern,
                        route_path=route_path,
                        method=method.upper(),
                    )
                    new_routes.append(route)
                    self.app.router.routes.append(route)

        fallback_path = f"{settings.mock_base_path}/{project_slug}/{{path:path}}"
        fallback_route = self._create_fallback_route(project_slug, fallback_path)
        new_routes.append(fallback_route)
        self.app.router.routes.append(fallback_route)

        self._project_routes[project_slug] = new_routes

    def _remove_project_routes(self, project_slug: str):
        routes_to_remove = self._project_routes.get(project_slug, [])
        if not routes_to_remove:
            return

        self.app.router.routes = [
            r for r in self.app.router.routes
            if r not in routes_to_remove
        ]
        self._project_routes[project_slug] = []

    def _create_mock_route(self, project_slug: str, path_pattern: str, route_path: str, method: str) -> Route:
        method_upper = method.upper()

        async def mock_endpoint(request: Request):
            start_time = time.time()

            spec = self._project_specs.get(project_slug)
            if not spec:
                duration = int((time.time() - start_time) * 1000)
                self._record(
                    project_slug=project_slug,
                    method=method_upper,
                    path=str(request.url.path),
                    query_params=dict(request.query_params),
                    headers=dict(request.headers),
                    status_code=404,
                    response_body={"error": "Project not found"},
                    duration_ms=duration,
                )
                return JSONResponse(
                    status_code=404,
                    content={"error": "Project not found"}
                )

            path_params = request.path_params or {}
            relative_path = path_pattern
            for key, value in path_params.items():
                relative_path = relative_path.replace("{" + key + "}", str(value))

            query_params = dict(request.query_params)
            headers_dict = dict(request.headers)

            status_code, body, content_type = generate_mock_response(
                spec=spec,
                path=relative_path,
                method=method_upper,
                query_params=query_params,
                headers=headers_dict,
            )

            duration = int((time.time() - start_time) * 1000)

            self._record(
                project_slug=project_slug,
                method=method_upper,
                path=str(request.url.path),
                query_params=query_params,
                headers=headers_dict,
                status_code=status_code,
                response_body=body,
                duration_ms=duration,
            )

            if content_type == "application/json":
                return JSONResponse(status_code=status_code, content=body)
            else:
                return Response(
                    content=body if isinstance(body, str) else json.dumps(body),
                    status_code=status_code,
                    media_type=content_type,
                )

        route = Route(
            path=route_path,
            endpoint=mock_endpoint,
            methods=[method_upper],
            name=f"mock_{project_slug}_{method}_{path_pattern}",
        )
        return route

    def _create_fallback_route(self, project_slug: str, fallback_path: str) -> Route:
        async def fallback_endpoint(request: Request):
            start_time = time.time()

            spec = self._project_specs.get(project_slug)
            if not spec:
                duration = int((time.time() - start_time) * 1000)
                self._record(
                    project_slug=project_slug,
                    method=request.method,
                    path=str(request.url.path),
                    query_params=dict(request.query_params),
                    headers=dict(request.headers),
                    status_code=404,
                    response_body={"error": "Project not found"},
                    duration_ms=duration,
                )
                return JSONResponse(
                    status_code=404,
                    content={"error": "Project not found"}
                )

            full_path = request.path_params.get("path", "")
            relative_path = "/" + full_path if not full_path.startswith("/") else full_path

            query_params = dict(request.query_params)
            headers_dict = dict(request.headers)

            status_code, body, content_type = generate_404_response(
                spec=spec,
                path=relative_path,
                method=request.method,
            )

            duration = int((time.time() - start_time) * 1000)

            self._record(
                project_slug=project_slug,
                method=request.method,
                path=str(request.url.path),
                query_params=query_params,
                headers=headers_dict,
                status_code=status_code,
                response_body=body,
                duration_ms=duration,
            )

            if content_type == "application/json":
                return JSONResponse(status_code=status_code, content=body)
            else:
                return Response(
                    content=body if isinstance(body, str) else json.dumps(body),
                    status_code=status_code,
                    media_type=content_type,
                )

        route = Route(
            path=fallback_path,
            endpoint=fallback_endpoint,
            methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"],
            name=f"mock_fallback_{project_slug}",
        )
        return route

    def _record(
        self,
        project_slug: str,
        method: str,
        path: str,
        query_params: Dict[str, str],
        headers: Dict[str, str],
        status_code: int,
        response_body: Any,
        duration_ms: int,
    ):
        if self._recording_callback:
            try:
                self._recording_callback(
                    project_slug=project_slug,
                    method=method,
                    path=path,
                    query_params=query_params,
                    headers=headers,
                    status_code=status_code,
                    response_body=response_body,
                    duration_ms=duration_ms,
                )
            except Exception:
                pass


_mock_router_manager: Optional[MockRouterManager] = None


def init_mock_router(app: FastAPI) -> MockRouterManager:
    global _mock_router_manager
    _mock_router_manager = MockRouterManager(app)
    return _mock_router_manager


def get_mock_router() -> MockRouterManager:
    global _mock_router_manager
    if _mock_router_manager is None:
        raise RuntimeError("MockRouterManager not initialized")
    return _mock_router_manager
