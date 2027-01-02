import asyncio
from typing import Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from .auth import require_auth
from .pm import pm

router = APIRouter()

# 共享连接池: 每次 API 请求不再新建 TCP 连接 (keep-alive 复用)
_api_client: Optional[httpx.AsyncClient] = None
_sse_client: Optional[httpx.AsyncClient] = None


def _get_api_client() -> httpx.AsyncClient:
    global _api_client
    if _api_client is None or _api_client.is_closed:
        _api_client = httpx.AsyncClient(
            timeout=httpx.Timeout(180.0, connect=5.0),
            limits=httpx.Limits(max_connections=64, max_keepalive_connections=32, keepalive_expiry=30.0),
            trust_env=False,
        )
    return _api_client


def _get_sse_client() -> httpx.AsyncClient:
    global _sse_client
    if _sse_client is None or _sse_client.is_closed:
        _sse_client = httpx.AsyncClient(
            timeout=httpx.Timeout(None, connect=5.0),
            limits=httpx.Limits(max_connections=32, max_keepalive_connections=16),
            trust_env=False,
        )
    return _sse_client


HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}


def _filter_headers(headers: Dict[str, str]) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for k, v in headers.items():
        lk = k.lower()
        if lk in HOP_BY_HOP_HEADERS or lk == "content-length" or lk == "host":
            continue
        result[k] = v
    return result


async def _close_stream(resp: httpx.Response):
    await resp.aclose()


@router.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_api(request: Request, path: str, _: bool = Depends(require_auth)):
    if not pm.host or not pm.port:
        raise HTTPException(status_code=503, detail="Backend target is not configured")

    target = f"http://{pm.host}:{pm.port}/api/{path}"

    method = request.method
    params = dict(request.query_params)
    headers = _filter_headers(dict(request.headers))
    accepts_event_stream = "text/event-stream" in request.headers.get("accept", "")

    body = await request.body()
    content = body if body else None

    try:
        if accepts_event_stream:
            client = _get_sse_client()
            proxy_request = client.build_request(
                method, target, params=params, headers=headers, content=content
            )
            resp = await client.send(proxy_request, stream=True)
            resp_headers = _filter_headers(dict(resp.headers))
            content_type = resp_headers.get("content-type")

            async def gen():
                try:
                    async for chunk in resp.aiter_bytes():
                        yield chunk
                except (asyncio.CancelledError, httpx.ReadError):
                    pass
                finally:
                    await _close_stream(resp)

            return StreamingResponse(
                gen(), status_code=resp.status_code, headers=resp_headers, media_type=content_type
            )

        client = _get_api_client()
        resp = await client.request(method, target, params=params, headers=headers, content=content)
        resp_headers = _filter_headers(dict(resp.headers))
        content_type = resp_headers.get("content-type")
        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=resp_headers,
            media_type=content_type,
        )
    except httpx.ConnectError as e:
        raise HTTPException(status_code=503, detail=f"Failed to connect backend: {e}")
    except httpx.ReadError as e:
        raise HTTPException(status_code=502, detail=f"Backend stream interrupted: {e}")
    except httpx.TimeoutException as e:
        raise HTTPException(status_code=504, detail=f"Backend timeout: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proxy error: {e}")
