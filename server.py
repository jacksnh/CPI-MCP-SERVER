import os
from typing import Any

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

# Load .env file from the same folder
load_dotenv()

CPI_BASE_URL = os.getenv("CPI_BASE_URL", "").rstrip("/")
CPI_TOKEN_URL = os.getenv("CPI_TOKEN_URL", "")
CPI_CLIENT_ID = os.getenv("CPI_CLIENT_ID", "")
CPI_CLIENT_SECRET = os.getenv("CPI_CLIENT_SECRET", "")

mcp = FastMCP("SAP CPI MCP Server", json_response=True)


def check_env() -> None:
    """
    Check that all required CPI environment variables are present.
    """
    missing = []

    if not CPI_BASE_URL:
        missing.append("CPI_BASE_URL")
    if not CPI_TOKEN_URL:
        missing.append("CPI_TOKEN_URL")
    if not CPI_CLIENT_ID:
        missing.append("CPI_CLIENT_ID")
    if not CPI_CLIENT_SECRET:
        missing.append("CPI_CLIENT_SECRET")

    if missing:
        raise RuntimeError(
            "Missing environment variables in .env file: " + ", ".join(missing)
        )


async def get_access_token() -> str:
    """
    Get OAuth access token from SAP BTP token service.
    """
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            CPI_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
            },
            auth=(
                CPI_CLIENT_ID,
                CPI_CLIENT_SECRET,
            ),
            headers={
                "Accept": "application/json",
            },
        )

        if response.status_code >= 400:
            raise RuntimeError(
                f"Token request failed. Status: {response.status_code}. "
                f"Response: {response.text}"
            )

        token_response = response.json()
        return token_response["access_token"]


async def cpi_get(path: str, params: dict[str, Any] | None = None) -> Any:
    """
    Generic GET helper for SAP CPI OData APIs.

    JSON is requested using Accept: application/json.
    Do not pass $format=json in params.
    """
    token = await get_access_token()

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(
            f"{CPI_BASE_URL}{path}",
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
        )

        if response.status_code >= 400:
            return {
                "success": False,
                "status_code": response.status_code,
                "url": str(response.url),
                "error": response.text,
            }

        if not response.text:
            return {
                "success": True,
                "status_code": response.status_code,
                "data": None,
            }

        try:
            return response.json()
        except Exception:
            return {
                "success": True,
                "status_code": response.status_code,
                "content_type": response.headers.get("content-type"),
                "url": str(response.url),
                "text": response.text[:5000],
            }


async def cpi_post(
    path: str,
    payload: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> Any:
    """
    Generic POST helper for SAP CPI OData APIs.

    JSON is requested using Accept: application/json.
    JSON payloads are sent using Content-Type: application/json.
    """
    token = await get_access_token()

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            f"{CPI_BASE_URL}{path}",
            params=params,
            json=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )

        if response.status_code >= 400:
            return {
                "success": False,
                "status_code": response.status_code,
                "url": str(response.url),
                "error": response.text,
            }

        if not response.text:
            return {
                "success": True,
                "status_code": response.status_code,
                "data": None,
            }

        try:
            return response.json()
        except Exception:
            return {
                "success": True,
                "status_code": response.status_code,
                "content_type": response.headers.get("content-type"),
                "url": str(response.url),
                "text": response.text[:5000],
            }


@mcp.tool()
async def health_check() -> dict:
    """
    Check whether the MCP server is running.
    """
    return {
        "status": "ok",
        "message": "SAP CPI MCP Server is running",
    }


@mcp.tool()
async def get_cpi_metadata() -> dict:
    """
    Get SAP CPI OData service metadata.

    Use this if an endpoint fails, to check which entity sets
    are available in your CPI tenant.
    """
    token = await get_access_token()

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(
            f"{CPI_BASE_URL}/api/v1/$metadata",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/xml",
            },
        )

        if response.status_code >= 400:
            return {
                "success": False,
                "status_code": response.status_code,
                "url": str(response.url),
                "error": response.text,
            }

        return {
            "success": True,
            "status_code": response.status_code,
            "content_type": response.headers.get("content-type"),
            "metadata": response.text[:20000],
        }


@mcp.tool()
async def list_integration_runtime_artifacts(top: int = 20) -> dict:
    """
    List deployed SAP CPI integration runtime artifacts.

    This usually returns deployed integration flows/artifacts.
    """
    return await cpi_get(
        "/api/v1/IntegrationRuntimeArtifacts",
        params={
            "$top": top,
        },
    )


@mcp.tool()
async def list_integration_packages(top: int = 20) -> dict:
    """
    List SAP CPI integration packages.

    Useful for checking design-time content packages.
    """
    return await cpi_get(
        "/api/v1/IntegrationPackages",
        params={
            "$top": top,
        },
    )


@mcp.tool()
async def list_message_processing_logs(top: int = 20) -> dict:
    """
    List recent SAP CPI message processing logs.
    """
    return await cpi_get(
        "/api/v1/MessageProcessingLogs",
        params={
            "$top": top,
            "$orderby": "LogStart desc",
        },
    )


@mcp.tool()
async def search_failed_messages(top: int = 20) -> dict:
    """
    Search recent failed SAP CPI message processing logs.
    """
    return await cpi_get(
        "/api/v1/MessageProcessingLogs",
        params={
            "$top": top,
            "$orderby": "LogStart desc",
            "$filter": "Status eq 'FAILED'",
        },
    )


@mcp.tool()
async def get_message_processing_log(message_guid: str) -> dict:
    """
    Get one SAP CPI message processing log by message GUID.

    Args:
        message_guid: The CPI message GUID.
    """
    return await cpi_get(
        f"/api/v1/MessageProcessingLogs('{message_guid}')",
    )


@mcp.tool()
async def get_integration_runtime_artifact(id: str) -> dict:
    """
    Get one deployed SAP CPI integration runtime artifact by ID.

    Args:
        id: Runtime artifact ID.
    """
    return await cpi_get(
        f"/api/v1/IntegrationRuntimeArtifacts('{id}')",
    )


if __name__ == "__main__":
    print("Starting SAP CPI MCP Server on http://127.0.0.1:8000/mcp")
    check_env()
    mcp.run(transport="stdio")