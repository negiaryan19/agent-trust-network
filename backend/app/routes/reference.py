"""Offline API reference generated from the application's OpenAPI schema."""

import html
import json

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

router = APIRouter()


@router.get("/docs", include_in_schema=False, response_class=HTMLResponse)
async def reference(request: Request):
    schema = request.app.openapi()
    entries = []
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            entries.append(
                f'<details><summary><b>{html.escape(method.upper())}</b> '
                f'<code>{html.escape(path)}</code><span>{html.escape(operation.get("summary", ""))}</span>'
                f'</summary><pre>{html.escape(json.dumps(operation, indent=2))}</pre></details>'
            )
    models = html.escape(json.dumps(schema.get("components", {}), indent=2))
    return HTMLResponse(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Relay · API reference</title><style>'
        'body{font:14px/1.6 system-ui,sans-serif;color:#172033;background:#f5f7fa;margin:0}'
        'main{max-width:1100px;margin:auto;padding:40px 20px}h1{letter-spacing:-1px}'
        'a{color:#4f46e5}details{border:1px solid #e4e7ec;background:white;border-radius:10px;margin:10px 0}'
        'summary{padding:16px;cursor:pointer;overflow-wrap:anywhere}b{color:#4f46e5;margin-right:12px}'
        'summary span{display:block;color:#667085;margin-top:4px}pre{overflow:auto;padding:20px;background:#f8fafc}'
        '</style></head><body><main><a href="/">← Relay workspace</a>'
        '<h1>API reference</h1><p>Expand an endpoint to inspect its inputs and responses. '
        'This reference works entirely offline. '
        '<a href="/openapi.json">Download the OpenAPI schema</a> for use with your API client.</p>'
        + "".join(entries)
        + f'<details><summary>Shared request and response schemas</summary><pre>{models}</pre></details>'
        '</main></body></html>'
    )


@router.get("/redoc", include_in_schema=False)
async def redoc():
    return RedirectResponse("/docs")
