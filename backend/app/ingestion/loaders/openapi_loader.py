"""OpenAPI / Swagger loader.

Parses an OpenAPI (or Swagger 2.0) spec from a local file or URL and converts it
into structured, citable `Document` objects -- one per operation (method + path)
-- rather than treating the spec as a wall of plain text. Each document captures
the endpoint summary, description, parameters, request body, and responses.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import requests
import yaml

from app.config import get_settings
from app.models.schemas import Document, SourceType

logger = logging.getLogger("ragdocs.openapi")

_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def _load_spec(path: str) -> dict[str, Any]:
    """Load a spec dict from a local JSON/YAML file or an http(s) URL."""

    if path.startswith("http://") or path.startswith("https://"):
        settings = get_settings()
        resp = requests.get(path, timeout=settings.request_timeout_seconds)
        resp.raise_for_status()
        raw = resp.text
    else:
        if not os.path.exists(path):
            raise FileNotFoundError(f"OpenAPI spec not found: {path}")
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()

    # YAML is a superset of JSON, so yaml.safe_load handles both formats.
    spec = yaml.safe_load(raw)
    if not isinstance(spec, dict):
        raise ValueError("OpenAPI spec did not parse into an object.")
    return spec


def _resolve_ref(spec: dict, ref: str) -> dict:
    """Resolve a local '#/...' JSON reference within the spec."""

    if not ref.startswith("#/"):
        return {}
    node: Any = spec
    for part in ref[2:].split("/"):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return {}
    return node if isinstance(node, dict) else {}


def _format_parameters(params: list[dict], spec: dict) -> list[str]:
    lines: list[str] = []
    for param in params:
        if "$ref" in param:
            param = _resolve_ref(spec, param["$ref"])
        name = param.get("name", "?")
        location = param.get("in", "")
        required = " (required)" if param.get("required") else ""
        desc = param.get("description", "")
        schema = param.get("schema", {})
        ptype = schema.get("type", param.get("type", ""))
        line = f"- {name} [{location}{', ' + ptype if ptype else ''}]{required}"
        if desc:
            line += f": {desc}"
        lines.append(line)
    return lines


def _format_request_body(body: dict, spec: dict) -> list[str]:
    if "$ref" in body:
        body = _resolve_ref(spec, body["$ref"])
    lines: list[str] = []
    desc = body.get("description")
    if desc:
        lines.append(f"Description: {desc}")
    content = body.get("content", {})
    for media_type, media in content.items():
        schema = media.get("schema", {})
        if "$ref" in schema:
            ref_name = schema["$ref"].split("/")[-1]
            lines.append(f"Body ({media_type}): {ref_name}")
        else:
            stype = schema.get("type", "object")
            props = ", ".join(schema.get("properties", {}).keys())
            lines.append(f"Body ({media_type}): {stype}" + (f" {{{props}}}" if props else ""))
    return lines


def _format_responses(responses: dict) -> list[str]:
    lines: list[str] = []
    for code, response in responses.items():
        if isinstance(response, dict):
            desc = response.get("description", "")
            lines.append(f"- {code}: {desc}".rstrip())
        else:
            lines.append(f"- {code}")
    return lines


def load_openapi(path: str, source_name: str | None = None) -> list[Document]:
    """Parse an OpenAPI/Swagger spec into one `Document` per operation."""

    spec = _load_spec(path)
    info = spec.get("info", {})
    title = source_name or info.get("title") or "API Reference"
    api_version = info.get("version", "")

    documents: list[Document] = []
    paths = spec.get("paths", {})

    for route, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        # Parameters declared at the path level apply to every operation.
        shared_params = path_item.get("parameters", [])

        for method, operation in path_item.items():
            if method.lower() not in _HTTP_METHODS or not isinstance(operation, dict):
                continue

            method_upper = method.upper()
            summary = operation.get("summary", "")
            description = operation.get("description", "")
            op_id = operation.get("operationId", "")
            tags = operation.get("tags", [])

            parts: list[str] = [f"{method_upper} {route}"]
            if summary:
                parts.append(f"Summary: {summary}")
            if description:
                parts.append(f"Description: {description}")
            if op_id:
                parts.append(f"Operation ID: {op_id}")
            if tags:
                parts.append(f"Tags: {', '.join(map(str, tags))}")

            params = shared_params + operation.get("parameters", [])
            if params:
                parts.append("Parameters:")
                parts.extend(_format_parameters(params, spec))

            if "requestBody" in operation:
                body_lines = _format_request_body(operation["requestBody"], spec)
                if body_lines:
                    parts.append("Request body:")
                    parts.extend(body_lines)

            responses = operation.get("responses", {})
            if responses:
                parts.append("Responses:")
                parts.extend(_format_responses(responses))

            documents.append(
                Document(
                    source_type=SourceType.openapi,
                    source_name=title,
                    section_title=summary or f"{method_upper} {route}",
                    url_or_page=f"{method_upper} {route}",
                    text="\n".join(parts),
                    extra={"method": method_upper, "route": route, "api_version": api_version},
                )
            )

    logger.info("OpenAPI loader parsed %d operation(s) from %s", len(documents), title)
    return documents
