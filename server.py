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


# ---------------------------------------------------------------------------
# Environment & auth helpers
# ---------------------------------------------------------------------------

def check_env() -> None:
    """Check that all required CPI environment variables are present."""
    missing = [
        name
        for name, val in [
            ("CPI_BASE_URL", CPI_BASE_URL),
            ("CPI_TOKEN_URL", CPI_TOKEN_URL),
            ("CPI_CLIENT_ID", CPI_CLIENT_ID),
            ("CPI_CLIENT_SECRET", CPI_CLIENT_SECRET),
        ]
        if not val
    ]
    if missing:
        raise RuntimeError(
            "Missing environment variables in .env file: " + ", ".join(missing)
        )


async def get_access_token() -> str:
    """Get OAuth access token from SAP BTP token service."""
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            CPI_TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(CPI_CLIENT_ID, CPI_CLIENT_SECRET),
            headers={"Accept": "application/json"},
        )
        if response.status_code >= 400:
            raise RuntimeError(
                f"Token request failed. Status: {response.status_code}. "
                f"Response: {response.text}"
            )
        return response.json()["access_token"]


def _odata_str(value: Any) -> str:
    """Escape a value for use inside single quotes in an OData key or filter."""
    return str(value).replace("'", "''")


async def cpi_get(path: str, params: dict[str, Any] | None = None) -> Any:
    """Generic GET helper for SAP CPI OData APIs (JSON)."""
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
            return {"success": True, "status_code": response.status_code, "data": None}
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
    """Generic POST helper for SAP CPI OData APIs (JSON)."""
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
            return {"success": True, "status_code": response.status_code, "data": None}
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


async def cpi_delete(path: str) -> Any:
    """Generic DELETE helper for SAP CPI OData APIs."""
    token = await get_access_token()
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.delete(
            f"{CPI_BASE_URL}{path}",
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
        return {"success": True, "status_code": response.status_code}


async def cpi_put(path: str, payload: dict[str, Any] | None = None) -> Any:
    """Generic PUT helper for SAP CPI OData APIs (JSON)."""
    token = await get_access_token()
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.put(
            f"{CPI_BASE_URL}{path}",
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
            return {"success": True, "status_code": response.status_code, "data": None}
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


# ===========================================================================
# Health & Metadata
# ===========================================================================

@mcp.tool()
async def health_check() -> dict:
    """Check whether the MCP server is running."""
    return {"status": "ok", "message": "SAP CPI MCP Server is running"}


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
            headers={"Authorization": f"Bearer {token}", "Accept": "application/xml"},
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


# ===========================================================================
# Integration Packages
# ===========================================================================

@mcp.tool()
async def list_integration_packages(top: int = 20) -> dict:
    """List SAP CPI integration packages (design-time content packages)."""
    return await cpi_get("/api/v1/IntegrationPackages", params={"$top": top})


@mcp.tool()
async def get_integration_package(package_id: str) -> dict:
    """
    Get a single integration package by ID.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(f"/api/v1/IntegrationPackages('{package_id}')")


@mcp.tool()
async def list_package_integration_designtime_artifacts(package_id: str) -> dict:
    """
    List all integration flow design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/IntegrationDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_value_mapping_artifacts(package_id: str) -> dict:
    """
    List all value-mapping design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/ValueMappingDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_message_mapping_artifacts(package_id: str) -> dict:
    """
    List all message-mapping design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/MessageMappingDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_script_collection_artifacts(package_id: str) -> dict:
    """
    List all script-collection design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/ScriptCollectionDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_data_type_artifacts(package_id: str) -> dict:
    """
    List all data-type design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/DataTypeDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_message_type_artifacts(package_id: str) -> dict:
    """
    List all message-type design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/MessageTypeDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_fault_message_type_artifacts(package_id: str) -> dict:
    """
    List all fault-message-type design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/FaultMessageTypeDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_service_interface_artifacts(package_id: str) -> dict:
    """
    List all service-interface design-time artifacts inside a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/ServiceInterfaceDesigntimeArtifacts"
    )


@mcp.tool()
async def list_package_custom_tags(package_id: str) -> dict:
    """
    List custom tags attached to a package.

    Args:
        package_id: The ID of the integration package.
    """
    return await cpi_get(
        f"/api/v1/IntegrationPackages('{package_id}')/CustomTags"
    )


# ===========================================================================
# Integration Design-time Artifacts (IFlows)
# ===========================================================================

@mcp.tool()
async def list_integration_designtime_artifacts(top: int = 20) -> dict:
    """List all integration flow design-time artifacts across the tenant."""
    return await cpi_get(
        "/api/v1/IntegrationDesigntimeArtifacts",
        params={"$top": top},
    )


@mcp.tool()
async def get_integration_designtime_artifact(artifact_id: str, version: str = "active") -> dict:
    """
    Get a single integration flow design-time artifact.

    Args:
        artifact_id: The artifact ID.
        version: The version string, e.g. 'active' or '1.0.0'.
    """
    return await cpi_get(
        f"/api/v1/IntegrationDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')"
    )


@mcp.tool()
async def get_integration_designtime_artifact_configurations(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Get the externalized configuration parameters of an integration flow.

    Args:
        artifact_id: The artifact ID.
        version: The version string, e.g. 'active'.
    """
    return await cpi_get(
        f"/api/v1/IntegrationDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')/Configurations"
    )


@mcp.tool()
async def update_integration_designtime_artifact_configuration(
    artifact_id: str,
    version: str,
    parameter_key: str,
    parameter_value: str,
    data_type: str = "xsd:string",
) -> dict:
    """
    Update a single externalized configuration parameter of an integration flow.

    Args:
        artifact_id: The artifact ID.
        version: The artifact version, e.g. 'active'.
        parameter_key: The configuration parameter key.
        parameter_value: The new value.
        data_type: The OData data type (default 'xsd:string').
    """
    return await cpi_put(
        f"/api/v1/IntegrationDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')"
        f"/Configurations('{parameter_key}')",
        payload={"ParameterValue": parameter_value, "DataType": data_type},
    )


@mcp.tool()
async def get_integration_designtime_artifact_resources(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    List resources (scripts, schemas, WSDLs, etc.) attached to an integration flow.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/IntegrationDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')/Resources"
    )


@mcp.tool()
async def deploy_integration_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Deploy (build & deploy) an integration flow design-time artifact to the runtime.

    Args:
        artifact_id: The artifact ID.
        version: The version to deploy, e.g. 'active'.
    """
    return await cpi_post(
        "/api/v1/DeployIntegrationDesigntimeArtifact",
        params={"Id": f"'{artifact_id}'", "Version": f"'{version}'"},
    )


@mcp.tool()
async def get_integration_designtime_artifact_design_guidelines(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Get design-guideline execution results for an integration flow.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/IntegrationDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')"
        f"/DesignGuidelineExecutionResults"
    )


# ===========================================================================
# Script Collection Design-time Artifacts
# ===========================================================================

@mcp.tool()
async def get_script_collection_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Get a single script-collection design-time artifact.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/ScriptCollectionDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')"
    )


@mcp.tool()
async def deploy_script_collection_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Deploy a script collection design-time artifact to the runtime.

    Args:
        artifact_id: The artifact ID.
        version: The version to deploy.
    """
    return await cpi_post(
        "/api/v1/DeployScriptCollectionDesigntimeArtifact",
        params={"Id": f"'{artifact_id}'", "Version": f"'{version}'"},
    )


@mcp.tool()
async def get_script_collection_resources(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    List resources inside a script collection design-time artifact.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/ScriptCollectionDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')/Resources"
    )


# ===========================================================================
# Message Mapping Design-time Artifacts
# ===========================================================================

@mcp.tool()
async def get_message_mapping_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Get a single message-mapping design-time artifact.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/MessageMappingDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')"
    )


@mcp.tool()
async def deploy_message_mapping_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Deploy a message-mapping design-time artifact to the runtime.

    Args:
        artifact_id: The artifact ID.
        version: The version to deploy.
    """
    return await cpi_post(
        "/api/v1/DeployMessageMappingDesigntimeArtifact",
        params={"Id": f"'{artifact_id}'", "Version": f"'{version}'"},
    )


# ===========================================================================
# Value Mapping Design-time Artifacts
# ===========================================================================

@mcp.tool()
async def get_value_mapping_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Get a single value-mapping design-time artifact.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/ValueMappingDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')"
    )


@mcp.tool()
async def deploy_value_mapping_designtime_artifact(
    artifact_id: str, version: str = "active"
) -> dict:
    """
    Deploy a value-mapping design-time artifact to the runtime.

    Args:
        artifact_id: The artifact ID.
        version: The version to deploy.
    """
    return await cpi_post(
        "/api/v1/DeployValueMappingDesigntimeArtifact",
        params={"Id": f"'{artifact_id}'", "Version": f"'{version}'"},
    )


@mcp.tool()
async def get_value_mapping_val_map_schema(artifact_id: str, version: str = "active") -> dict:
    """
    Get value-map schemas (source/target agency + ID mappings) for a value-mapping artifact.

    Args:
        artifact_id: The artifact ID.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/ValueMappingDesigntimeArtifacts(Id='{artifact_id}',Version='{version}')/ValMapSchema"
    )


# ===========================================================================
# Integration Runtime Artifacts
# ===========================================================================

@mcp.tool()
async def list_integration_runtime_artifacts(top: int = 20) -> dict:
    """List deployed SAP CPI integration runtime artifacts."""
    return await cpi_get(
        "/api/v1/IntegrationRuntimeArtifacts",
        params={"$top": top},
    )


@mcp.tool()
async def get_integration_runtime_artifact(id: str) -> dict:
    """
    Get one deployed SAP CPI integration runtime artifact by ID.

    Args:
        id: Runtime artifact ID.
    """
    return await cpi_get(f"/api/v1/IntegrationRuntimeArtifacts('{id}')")


@mcp.tool()
async def undeploy_integration_runtime_artifact(id: str) -> dict:
    """
    Undeploy (remove from runtime) an integration artifact.

    Args:
        id: Runtime artifact ID.
    """
    return await cpi_delete(f"/api/v1/IntegrationRuntimeArtifacts('{id}')")


@mcp.tool()
async def get_runtime_artifact_error_information(id: str) -> dict:
    """
    Get error information for a deployed runtime artifact (useful when status is ERROR).

    Args:
        id: Runtime artifact ID.
    """
    return await cpi_get(
        f"/api/v1/IntegrationRuntimeArtifacts('{id}')/ErrorInformation"
    )


@mcp.tool()
async def get_build_and_deploy_status(task_id: str) -> dict:
    """
    Poll the status of an async build-and-deploy task.

    Args:
        task_id: The task ID returned by a deploy operation.
    """
    return await cpi_get(f"/api/v1/BuildAndDeployStatus(TaskId='{task_id}')")


# ===========================================================================
# Message Processing Logs
# ===========================================================================

@mcp.tool()
async def list_message_processing_logs(top: int = 20) -> dict:
    """List recent SAP CPI message processing logs, newest first."""
    return await cpi_get(
        "/api/v1/MessageProcessingLogs",
        params={"$top": top, "$orderby": "LogStart desc"},
    )


@mcp.tool()
async def search_failed_messages(top: int = 20) -> dict:
    """Search recent failed SAP CPI message processing logs."""
    return await cpi_get(
        "/api/v1/MessageProcessingLogs",
        params={
            "$top": top,
            "$orderby": "LogStart desc",
            "$filter": "Status eq 'FAILED'",
        },
    )


@mcp.tool()
async def search_messages_by_status(status: str, top: int = 20) -> dict:
    """
    Search message processing logs by status.

    Args:
        status: One of COMPLETED, FAILED, PROCESSING, RETRY, ESCALATED, DISCARDED, ABANDONED.
        top: Maximum number of results.
    """
    return await cpi_get(
        "/api/v1/MessageProcessingLogs",
        params={
            "$top": top,
            "$orderby": "LogStart desc",
            "$filter": f"Status eq '{status}'",
        },
    )


@mcp.tool()
async def search_messages_by_integration_flow(
    iflow_id: str, top: int = 20
) -> dict:
    """
    Search message processing logs for a specific integration flow.

    Args:
        iflow_id: The integration flow artifact ID.
        top: Maximum number of results.
    """
    return await cpi_get(
        "/api/v1/MessageProcessingLogs",
        params={
            "$top": top,
            "$orderby": "LogStart desc",
            "$filter": f"IntegrationFlowName eq '{_odata_str(iflow_id)}'",
        },
    )


@mcp.tool()
async def get_message_processing_log(message_guid: str) -> dict:
    """
    Get one SAP CPI message processing log by message GUID.

    Args:
        message_guid: The CPI message GUID.
    """
    return await cpi_get(f"/api/v1/MessageProcessingLogs('{_odata_str(message_guid)}')")


@mcp.tool()
async def get_message_processing_log_runs(message_guid: str) -> dict:
    """
    Get the processing runs for a message (run level, not the individual steps).

    Each run carries RunStart, RunStop, LogLevel and OverallState plus a deferred
    RunSteps navigation. Use get_message_processing_log_run_steps to walk the steps.

    Args:
        message_guid: The CPI message GUID.
    """
    return await cpi_get(
        f"/api/v1/MessageProcessingLogs('{_odata_str(message_guid)}')/Runs"
    )


@mcp.tool()
async def get_message_processing_log_run_steps(
    message_guid: str,
    run_id: str | None = None,
    child_count: int | None = None,
) -> dict:
    """
    Get the run steps (processing timeline) for a CPI message.

    Walks MessageProcessingLogs->Runs->RunSteps when run_id is not given. Per step
    trace messages are only available while the tenant keeps them and only when the
    iFlow ran with log level TRACE; otherwise the trace list is empty.

    Known API constraints, verified against the runtime OData service:
      - Trace messages are only reachable through
        MessageProcessingLogRunSteps(RunId='..',ChildCount=n)/TraceMessages. The
        TraceMessages entity set itself answers HTTP 501.
      - A single step must be addressed by its RunId/ChildCount key. $filter on
        ChildCount silently returns zero rows and $expand answers HTTP 501, so this
        tool issues one request per step.
      - Exchange/message properties are not retrievable on this service version: the
        MessageProcessingLogRunStepProperties entity set answers HTTP 500 "Only
        retrievable via $expand" while $expand is not implemented. Read payload
        retention through get_message_processing_log_attachments instead.

    Args:
        message_guid: The CPI message GUID.
        run_id: Skip the Runs lookup and use a known run id directly.
        child_count: Return only this step of the run instead of all steps.
    """
    guid = _odata_str(message_guid)

    run_ids: list[str] = []
    if run_id:
        run_ids = [run_id]
    else:
        runs = await cpi_get(f"/api/v1/MessageProcessingLogs('{guid}')/Runs")
        run_ids = [run["Id"] for run in runs.get("d", {}).get("results", [])]
        if not run_ids:
            return {"success": True, "runs": [], "steps": []}

    steps: list[dict[str, Any]] = []
    for rid in run_ids:
        escaped_run = _odata_str(rid)
        if child_count is not None:
            # $filter on ChildCount returns no rows here; the step is addressable by key.
            single = await cpi_get(
                f"/api/v1/MessageProcessingLogRunSteps(RunId='{escaped_run}',ChildCount={int(child_count)})"
            )
            raw_steps = single.get("d")
            listed = [raw_steps] if isinstance(raw_steps, dict) else []
        else:
            result = await cpi_get(
                f"/api/v1/MessageProcessingLogRuns('{escaped_run}')/RunSteps"
            )
            listed = result.get("d", {}).get("results", [])

        for step in listed:
            entry = {
                "RunId": rid,
                "ChildCount": step.get("ChildCount"),
                "ModelStepId": step.get("ModelStepId"),
                "StepId": step.get("StepId"),
                "Activity": step.get("Activity"),
                "BranchId": step.get("BranchId"),
                "Status": step.get("Status"),
                "StepStart": step.get("StepStart"),
                "StepStop": step.get("StepStop"),
            }
            traces = await cpi_get(
                "/api/v1/MessageProcessingLogRunSteps("
                f"RunId='{escaped_run}',ChildCount={step['ChildCount']})/TraceMessages"
            )
            entry["TraceCount"] = len(traces.get("d", {}).get("results", []))
            steps.append(entry)

    return {"success": True, "runs": run_ids, "steps": steps}


@mcp.tool()
async def get_message_processing_log_attachments(message_guid: str) -> dict:
    """
    Get the attachments (e.g. persisted payloads) for a message processing log.

    Args:
        message_guid: The CPI message GUID.
    """
    return await cpi_get(
        f"/api/v1/MessageProcessingLogs('{_odata_str(message_guid)}')/Attachments"
    )


@mcp.tool()
async def get_message_processing_log_error_information(message_guid: str) -> dict:
    """
    Get the error information for a failed message processing log.

    Args:
        message_guid: The CPI message GUID.
    """
    return await cpi_get(
        f"/api/v1/MessageProcessingLogs('{_odata_str(message_guid)}')/ErrorInformation"
    )


@mcp.tool()
async def get_message_processing_log_custom_header_properties(
    message_guid: str,
) -> dict:
    """
    Get custom header properties logged for a message.

    Args:
        message_guid: The CPI message GUID.
    """
    return await cpi_get(
        f"/api/v1/MessageProcessingLogs('{_odata_str(message_guid)}')/CustomHeaderProperties"
    )


# ===========================================================================
# Number Ranges
# ===========================================================================

@mcp.tool()
async def list_number_ranges(top: int = 20) -> dict:
    """List deployed number range objects on the tenant."""
    return await cpi_get("/api/v1/NumberRanges")


@mcp.tool()
async def get_number_range(name: str) -> dict:
    """
    Get a single number range object by name.

    Args:
        name: The number range name.
    """
    return await cpi_get(f"/api/v1/NumberRanges('{name}')")


@mcp.tool()
async def create_number_range(
    name: str,
    description: str,
    max_value: str,
    min_value: str,
    current_value: str,
    field_length: str,
    rotate: str = "false",
) -> dict:
    """
    Create a new number range object.

    Args:
        name: Unique name for the number range.
        description: Human-readable description.
        max_value: Maximum value (as string).
        min_value: Minimum value (as string).
        current_value: Starting/current value (as string).
        field_length: Length of the number field (as string).
        rotate: Whether the range rotates ('true'/'false').
    """
    return await cpi_post(
        "/api/v1/NumberRanges",
        payload={
            "Name": name,
            "Description": description,
            "MaxValue": max_value,
            "MinValue": min_value,
            "CurrentValue": current_value,
            "FieldLength": field_length,
            "Rotate": rotate,
        },
    )


@mcp.tool()
async def delete_number_range(name: str) -> dict:
    """
    Delete a number range object.

    Args:
        name: The number range name.
    """
    return await cpi_delete(f"/api/v1/NumberRanges('{name}')")


# ===========================================================================
# Entry Points
# ===========================================================================

@mcp.tool()
async def list_entry_points(top: int = 50) -> dict:
    """
    List all service entry points exposed by the tenant
    (e.g. HTTP, SFTP, SOAP, REST endpoints).
    """
    # NOTE: EntryPoints are accessible as a navigation from ServiceEndpoints, not as a root entity on all tenants
    return await cpi_get("/api/v1/EntryPoints")


# ===========================================================================
# Service Endpoints
# ===========================================================================

@mcp.tool()
async def list_service_endpoints(top: int = 50) -> dict:
    """List all service endpoints available on the CPI tenant."""
    return await cpi_get("/api/v1/ServiceEndpoints", params={"$top": top})


@mcp.tool()
async def get_service_endpoint(id: str) -> dict:
    """
    Get a single service endpoint by ID.

    Args:
        id: The service endpoint ID.
    """
    return await cpi_get(f"/api/v1/ServiceEndpoints('{id}')")


# ===========================================================================
# Security Material – Keystore
# ===========================================================================

@mcp.tool()
async def list_keystore_entries(top: int = 50) -> dict:
    """List all keystore entries (certificates, keys) on the tenant."""
    return await cpi_get("/api/v1/KeystoreEntries")


@mcp.tool()
async def get_keystore_entry(hex_alias: str) -> dict:
    """
    Get a single keystore entry by its hex-encoded alias.

    Args:
        hex_alias: The hex-encoded alias of the keystore entry.
    """
    return await cpi_get(f"/api/v1/KeystoreEntries('{hex_alias}')")


@mcp.tool()
async def delete_keystore_entry(hex_alias: str) -> dict:
    """
    Delete a keystore entry.

    Args:
        hex_alias: The hex-encoded alias of the keystore entry.
    """
    return await cpi_delete(f"/api/v1/KeystoreEntries('{hex_alias}')")


# ===========================================================================
# Security Material – Secure Parameters (User Credentials)
# ===========================================================================

@mcp.tool()
async def list_secure_parameters(top: int = 50) -> dict:
    """List all user-credential / secure-parameter artifacts on the tenant.
    Requires SecurityArtifact role. May return 403 if insufficient permissions.
    """
    return await cpi_get("/api/v1/SecureParameters", params={"$top": top})


@mcp.tool()
async def get_secure_parameter(name: str) -> dict:
    """
    Get a single secure parameter by name (metadata only, value is masked).

    Args:
        name: The secure parameter name.
    """
    return await cpi_get(f"/api/v1/SecureParameters('{name}')")


@mcp.tool()
async def create_secure_parameter(
    name: str, description: str, secure_param: str
) -> dict:
    """
    Create a new secure parameter (user credential) artifact.

    Args:
        name: Unique name.
        description: Human-readable description.
        secure_param: The secret value to store.
    """
    return await cpi_post(
        "/api/v1/SecureParameters",
        payload={
            "Name": name,
            "Description": description,
            "SecureParam": secure_param,
        },
    )


@mcp.tool()
async def delete_secure_parameter(name: str) -> dict:
    """
    Delete a secure parameter artifact.

    Args:
        name: The secure parameter name.
    """
    return await cpi_delete(f"/api/v1/SecureParameters('{name}')")


# ===========================================================================
# Security Material – OAuth2 Client Credentials
# ===========================================================================

@mcp.tool()
async def list_oauth2_client_credentials(top: int = 50) -> dict:
    """List all OAuth2 client credential artifacts on the tenant.
    Requires SecurityArtifact role. May return 403 if insufficient permissions.
    """
    return await cpi_get("/api/v1/OAuth2ClientCredentials", params={"$top": top})


@mcp.tool()
async def get_oauth2_client_credential(name: str) -> dict:
    """
    Get a single OAuth2 client credential artifact by name.

    Args:
        name: The credential name.
    """
    return await cpi_get(f"/api/v1/OAuth2ClientCredentials('{name}')")


@mcp.tool()
async def create_oauth2_client_credential(
    name: str,
    description: str,
    token_service_url: str,
    client_id: str,
    client_secret: str,
    client_authentication: str = "SendAsBody",
    scope: str = "",
    scope_content_type: str = "FORM",
) -> dict:
    """
    Create a new OAuth2 client credential artifact.

    Args:
        name: Unique name.
        description: Human-readable description.
        token_service_url: The OAuth2 token endpoint URL.
        client_id: OAuth2 client ID.
        client_secret: OAuth2 client secret.
        client_authentication: 'SendAsBody' or 'SendAsHeader'.
        scope: Optional scope string.
        scope_content_type: 'FORM' or 'JSON'.
    """
    return await cpi_post(
        "/api/v1/OAuth2ClientCredentials",
        payload={
            "Name": name,
            "Description": description,
            "TokenServiceUrl": token_service_url,
            "ClientId": client_id,
            "ClientSecret": client_secret,
            "ClientAuthentication": client_authentication,
            "Scope": scope,
            "ScopeContentType": scope_content_type,
        },
    )


@mcp.tool()
async def delete_oauth2_client_credential(name: str) -> dict:
    """
    Delete an OAuth2 client credential artifact.

    Args:
        name: The credential name.
    """
    return await cpi_delete(f"/api/v1/OAuth2ClientCredentials('{name}')")


# ===========================================================================
# Security Material – Certificate-to-User Mappings
# ===========================================================================

@mcp.tool()
async def list_certificate_user_mappings(top: int = 50) -> dict:
    """List all certificate-to-user mappings configured on the tenant.
    Requires SecurityArtifact role. May return 404 if not available on this tenant edition.
    """
    return await cpi_get("/api/v1/CertificateUserMappings", params={"$top": top})


@mcp.tool()
async def get_certificate_user_mapping(id: str) -> dict:
    """
    Get a single certificate-to-user mapping by ID.

    Args:
        id: The mapping ID.
    """
    return await cpi_get(f"/api/v1/CertificateUserMappings('{id}')")


@mcp.tool()
async def delete_certificate_user_mapping(id: str) -> dict:
    """
    Delete a certificate-to-user mapping.

    Args:
        id: The mapping ID.
    """
    return await cpi_delete(f"/api/v1/CertificateUserMappings('{id}')")


# ===========================================================================
# Security Material – Known Hosts (SSH)
# ===========================================================================

@mcp.tool()
async def list_ssh_known_hosts(top: int = 50) -> dict:
    """List all SSH known-hosts entries on the tenant.
    Requires SecurityArtifact role. May return 404 if not available on this tenant edition.
    """
    return await cpi_get("/api/v1/SshKnownHosts", params={"$top": top})


@mcp.tool()
async def get_ssh_known_host(name: str) -> dict:
    """
    Get a single SSH known-host entry by name.

    Args:
        name: The known-host entry name.
    """
    return await cpi_get(f"/api/v1/SshKnownHosts('{name}')")


@mcp.tool()
async def delete_ssh_known_host(name: str) -> dict:
    """
    Delete an SSH known-host entry.

    Args:
        name: The known-host entry name.
    """
    return await cpi_delete(f"/api/v1/SshKnownHosts('{name}')")


# ===========================================================================
# Security Material – Security Artifact Descriptors
# ===========================================================================

@mcp.tool()
async def list_security_artifact_descriptors(top: int = 50) -> dict:
    """
    List all security artifact descriptors (high-level view of all security objects).
    """
    # NOTE: endpoint path varies by tenant; may not be available on trial
    return await cpi_get("/api/v1/SecurityArtifactDescriptors")


# ===========================================================================
# Custom Tag Configurations
# ===========================================================================

@mcp.tool()
async def list_custom_tag_configurations() -> dict:
    """List the custom tag configurations defined for the tenant."""
    return await cpi_get("/api/v1/CustomTagConfigurations")


@mcp.tool()
async def get_custom_tag_configuration(id: str) -> dict:
    """
    Get a specific custom tag configuration by ID.

    Args:
        id: The custom tag configuration ID.
    """
    return await cpi_get(f"/api/v1/CustomTagConfigurations('{id}')")


# ===========================================================================
# MDI Delta Tokens
# ===========================================================================

@mcp.tool()
async def list_mdi_delta_tokens(top: int = 20) -> dict:
    """List MDI (Master Data Integration) delta tokens stored on the tenant."""
    # NOTE: MDIDeltaTokens not available on all tenant editions
    return await cpi_get("/api/v1/MDIDeltaTokens")


@mcp.tool()
async def get_mdi_delta_token(operation: str, entity: str, version: str) -> dict:
    """
    Get a specific MDI delta token.

    Args:
        operation: The MDI operation name.
        entity: The MDI entity name.
        version: The version string.
    """
    return await cpi_get(
        f"/api/v1/MDIDeltaTokens(Operation='{operation}',Entity='{entity}',Version='{version}')"
    )


# ===========================================================================
# Data Stores
# ===========================================================================

@mcp.tool()
async def list_data_stores(top: int = 20) -> dict:
    """List all data stores on the tenant (used by Data Store operations in iFlows).
    Requires DataStoreViewer role. May return 403 if insufficient permissions.
    """
    return await cpi_get("/api/v1/DataStores", params={"$top": top})


@mcp.tool()
async def get_data_store(data_store_name: str, integration_flow: str) -> dict:
    """
    Get a specific data store.

    Args:
        data_store_name: The data store name.
        integration_flow: The integration flow that owns the data store.
    """
    return await cpi_get(
        f"/api/v1/DataStores(DataStoreName='{data_store_name}',"
        f"IntegrationFlow='{integration_flow}')"
    )


@mcp.tool()
async def list_data_store_entries(
    data_store_name: str, integration_flow: str, top: int = 20
) -> dict:
    """
    List entries inside a data store.

    Args:
        data_store_name: The data store name.
        integration_flow: The integration flow that owns the data store.
        top: Maximum number of entries to return.
    """
    return await cpi_get(
        f"/api/v1/DataStores(DataStoreName='{data_store_name}',"
        f"IntegrationFlow='{integration_flow}')/Entries",
        params={"$top": top},
    )


@mcp.tool()
async def get_data_store_entry(
    data_store_name: str, integration_flow: str, entry_id: str
) -> dict:
    """
    Get a single data store entry.

    Args:
        data_store_name: The data store name.
        integration_flow: The integration flow that owns the data store.
        entry_id: The entry ID.
    """
    return await cpi_get(
        f"/api/v1/DataStores(DataStoreName='{data_store_name}',"
        f"IntegrationFlow='{integration_flow}')/Entries('{entry_id}')"
    )


@mcp.tool()
async def delete_data_store_entry(
    data_store_name: str, integration_flow: str, entry_id: str
) -> dict:
    """
    Delete a single data store entry.

    Args:
        data_store_name: The data store name.
        integration_flow: The integration flow that owns the data store.
        entry_id: The entry ID.
    """
    return await cpi_delete(
        f"/api/v1/DataStores(DataStoreName='{data_store_name}',"
        f"IntegrationFlow='{integration_flow}')/Entries('{entry_id}')"
    )


# ===========================================================================
# Variables
# ===========================================================================

@mcp.tool()
async def list_variables(top: int = 50) -> dict:
    """List all global variables stored on the tenant.
    Requires DataStoreViewer role. May return 403 if insufficient permissions.
    """
    return await cpi_get("/api/v1/Variables", params={"$top": top})


@mcp.tool()
async def get_variable(variable_name: str, integration_flow: str) -> dict:
    """
    Get a single variable by name and owning integration flow.

    Args:
        variable_name: The variable name.
        integration_flow: The integration flow that owns the variable.
    """
    return await cpi_get(
        f"/api/v1/Variables(VariableName='{variable_name}',"
        f"IntegrationFlow='{integration_flow}')"
    )


@mcp.tool()
async def delete_variable(variable_name: str, integration_flow: str) -> dict:
    """
    Delete a variable.

    Args:
        variable_name: The variable name.
        integration_flow: The integration flow that owns the variable.
    """
    return await cpi_delete(
        f"/api/v1/Variables(VariableName='{variable_name}',"
        f"IntegrationFlow='{integration_flow}')"
    )


# ===========================================================================
# Message Stores
# ===========================================================================

@mcp.tool()
async def list_message_store_entries(top: int = 20) -> dict:
    """List entries in the message store (JMS queues / message stores).
    Requires MessageStoreViewer role. May return 403 if insufficient permissions.
    """
    return await cpi_get("/api/v1/MessageStoreEntries", params={"$top": top})


@mcp.tool()
async def get_message_store_entry(id: str) -> dict:
    """
    Get a single message store entry by ID.

    Args:
        id: The message store entry ID.
    """
    return await cpi_get(f"/api/v1/MessageStoreEntries('{id}')")


@mcp.tool()
async def delete_message_store_entry(id: str) -> dict:
    """
    Delete a message store entry.

    Args:
        id: The message store entry ID.
    """
    return await cpi_delete(f"/api/v1/MessageStoreEntries('{id}')")


# ===========================================================================
# JMS Queues
# ===========================================================================

@mcp.tool()
async def list_jms_queues(top: int = 50) -> dict:
    """List all JMS queues provisioned on the tenant.
    Requires JMS runtime. May return 403 on trial tenants without JMS.
    """
    return await cpi_get("/api/v1/JmsQueues", params={"$top": top})


# ===========================================================================
# Log Configuration (iFlow trace / log levels)
# ===========================================================================

@mcp.tool()
async def list_log_configurations(top: int = 50) -> dict:
    """List the log-level configuration for all integration flows."""
    return await cpi_get("/api/v1/configurations/integrationflows")


@mcp.tool()
async def get_log_configuration(artifact_symbolic_name: str) -> dict:
    """
    Get the log-level configuration for a specific integration flow.

    Args:
        artifact_symbolic_name: The symbolic name of the iFlow artifact.
    """
    return await cpi_get(
        f"/api/v1/configurations/integrationflows/'{artifact_symbolic_name}'"
    )


@mcp.tool()
async def update_log_configuration(
    artifact_symbolic_name: str, log_level: str
) -> dict:
    """
    Update the log level for a specific integration flow.

    Args:
        artifact_symbolic_name: The symbolic name of the iFlow artifact.
        log_level: One of NONE, ERROR, INFO, DEBUG, TRACE.
    """
    return await cpi_put(
        f"/api/v1/configurations/integrationflows/'{artifact_symbolic_name}'",
        payload={"logLevel": log_level},
    )


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":
    print("Starting SAP CPI MCP Server on stdio transport")
    check_env()
    mcp.run(transport="stdio")
