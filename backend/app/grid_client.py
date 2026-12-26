from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from .jsonl_parser import JsonlParseError, decode_jsonl_payload, parse_grid_jsonl_lines
from .models import ParsedSeries

DEFAULT_CENTRAL_DATA_URL = os.getenv(
    "GRID_CENTRAL_DATA_URL", "https://api-op.grid.gg/central-data/graphql"
)
DEFAULT_SERIES_STATE_URL = os.getenv(
    "GRID_SERIES_STATE_URL", "https://api-op.grid.gg/live-data-feed/series-state/graphql"
)
DEFAULT_FILE_DOWNLOAD_URL = os.getenv(
    "GRID_FILE_DOWNLOAD_URL", "https://api.grid.gg/file-download"
)

RETRYABLE_STATUS_CODES = {429, 502, 503, 504}
MAX_RETRIES = 2

LOL_SERIES_QUERY = """
query GetLolSeries($first: Int!, $titleId: ID!) {
  allSeries(first: $first, filter: { titleId: $titleId }) {
    edges {
      node {
        id
        startTimeScheduled
        format {
          name
        }
        tournament {
          id
          name
        }
        teams {
          baseInfo {
            id
            name
          }
        }
      }
    }
  }
}
"""

TITLES_QUERY = """
query GetTitles {
  titles {
    id
    name
  }
}
"""

SERIES_STATE_QUERY = """
query GetSeriesState($id: ID!) {
  seriesState(id: $id) {
    id
    started
    finished
    teams {
      id
      name
      won
      score
    }
    games {
      sequenceNumber
      finished
      draftActions {
        type
        sequenceNumber
        drafter {
          id
        }
        draftable {
          id
          name
        }
      }
    }
  }
}
"""


class GridApiError(Exception):
    """Raised when GRID API calls fail, return invalid payloads, or lack backend credentials."""


class GridClient:
    """
    Official GRID Central Data, Series State GraphQL & File Download REST API client.

    Security: Reads GRID_API_KEY strictly from backend environment variables.
    """

    def __init__(
        self,
        central_data_url: str = DEFAULT_CENTRAL_DATA_URL,
        series_state_url: str = DEFAULT_SERIES_STATE_URL,
        file_download_url: str = DEFAULT_FILE_DOWNLOAD_URL,
    ) -> None:
        self.api_key = (os.getenv("GRID_API_KEY") or "").strip()
        self.central_data_url = central_data_url.rstrip("/")
        self.series_state_url = series_state_url.rstrip("/")
        self.file_download_url = file_download_url.rstrip("/")

    def is_key_configured(self) -> bool:
        return bool(self.api_key)

    def _headers(self, json_content: bool = True) -> Dict[str, str]:
        if not self.api_key:
            raise GridApiError(
                "GRID_API_KEY is not configured in backend environment variables (.env). "
                "Live GRID requests cannot proceed without a backend API key."
            )
        hdrs = {"x-api-key": self.api_key}
        if json_content:
            hdrs["Content-Type"] = "application/json"
        return hdrs

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        *,
        headers: Dict[str, str],
        json_body: Optional[Dict[str, Any]] = None,
        timeout_sec: float = 20.0,
        follow_redirects: bool = False,
    ) -> httpx.Response:
        last_exc: Optional[Exception] = None
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_sec), follow_redirects=follow_redirects
        ) as client:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    resp = await client.request(
                        method, url, headers=headers, json=json_body
                    )
                    if resp.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_RETRIES:
                        await asyncio.sleep(0.4 * (attempt + 1))
                        continue
                    return resp
                except httpx.RequestError as exc:
                    last_exc = exc
                    if attempt < MAX_RETRIES:
                        await asyncio.sleep(0.4 * (attempt + 1))
                        continue
                    raise GridApiError(
                        f"Network error contacting GRID endpoint after {MAX_RETRIES + 1} attempts: {type(exc).__name__}"
                    ) from exc
        raise GridApiError(f"GRID request failed: {last_exc}")

    def _validate_graphql_response(self, resp: httpx.Response, label: str) -> Dict[str, Any]:
        if resp.status_code in (401, 403):
            raise GridApiError(f"{label} authentication failed (HTTP {resp.status_code}). Check backend GRID_API_KEY.")
        if resp.status_code >= 400:
            raise GridApiError(f"{label} returned HTTP {resp.status_code}.")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise GridApiError(f"{label} returned non-JSON response.") from exc
        if not isinstance(payload, dict):
            raise GridApiError(f"{label} returned unexpected payload type.")
        if payload.get("errors"):
            first_err = payload["errors"][0] if isinstance(payload["errors"], list) else payload["errors"]
            msg = first_err.get("message", str(first_err)) if isinstance(first_err, dict) else str(first_err)
            raise GridApiError(f"{label} GraphQL error: {msg}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise GridApiError(f"{label} missing 'data' object in response.")
        return data

    async def verify_connection(self) -> Dict[str, Any]:
        """Verify live GRID API connectivity by querying LoL title metadata."""
        title_id = await self.discover_lol_title_id()
        return {
            "connected": True,
            "lol_title_id": title_id,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }

    async def discover_lol_title_id(self) -> str:
        resp = await self._request_with_retry(
            "POST",
            self.central_data_url,
            headers=self._headers(),
            json_body={"query": TITLES_QUERY},
        )
        data = self._validate_graphql_response(resp, "GRID Central Data")
        titles = data.get("titles")
        if not isinstance(titles, list):
            raise GridApiError("GRID Central Data returned invalid 'titles' structure.")
        for title in titles:
            if not isinstance(title, dict):
                continue
            name = str(title.get("name") or "").lower()
            if "league of legends" in name or name == "lol":
                return str(title.get("id") or "3")
        return "3"

    async def list_recent_lol_series(self, first: int = 15) -> List[Dict[str, Any]]:
        title_id = await self.discover_lol_title_id()
        resp = await self._request_with_retry(
            "POST",
            self.central_data_url,
            headers=self._headers(),
            json_body={
                "query": LOL_SERIES_QUERY,
                "variables": {"first": first, "titleId": title_id},
            },
        )
        data = self._validate_graphql_response(resp, "GRID Central Data")
        edges = ((data.get("allSeries") or {}).get("edges")) if isinstance(data.get("allSeries"), dict) else None
        if not isinstance(edges, list):
            raise GridApiError("GRID Central Data returned unexpected 'allSeries.edges' payload.")

        results: List[Dict[str, Any]] = []
        for edge in edges:
            node = edge.get("node") if isinstance(edge, dict) else None
            if not isinstance(node, dict) or not node.get("id"):
                continue
            raw_teams = node.get("teams") if isinstance(node.get("teams"), list) else []
            teams = [
                str(((t.get("baseInfo") or {}).get("name")) or "Unknown")
                for t in raw_teams
                if isinstance(t, dict)
            ]
            fmt_obj = node.get("format") if isinstance(node.get("format"), dict) else {}
            tour_obj = node.get("tournament") if isinstance(node.get("tournament"), dict) else {}
            results.append(
                {
                    "series_id": str(node["id"]),
                    "scheduled": node.get("startTimeScheduled"),
                    "format": str(fmt_obj.get("name") or "Bo3"),
                    "tournament": str(tour_obj.get("name") or "Pro Series"),
                    "teams": teams,
                }
            )
        return results

    async def fetch_series_state(self, series_id: str) -> Dict[str, Any]:
        clean_id = series_id.strip()
        if not clean_id:
            raise GridApiError("Series ID cannot be empty.")
        resp = await self._request_with_retry(
            "POST",
            self.series_state_url,
            headers=self._headers(),
            json_body={"query": SERIES_STATE_QUERY, "variables": {"id": clean_id}},
        )
        data = self._validate_graphql_response(resp, "GRID Series State")
        state = data.get("seriesState")
        if not isinstance(state, dict):
            raise GridApiError(f"GRID Series State returned no state for series '{clean_id}'.")
        return state

    async def download_and_parse_series(self, series_id: str) -> ParsedSeries:
        clean_id = series_id.strip()
        if not clean_id:
            raise GridApiError("Series ID cannot be empty.")
        headers = self._headers(json_content=False)

        events_url = f"{self.file_download_url}/events/grid/series/{clean_id}"
        resp = await self._request_with_retry(
            "GET",
            events_url,
            headers=headers,
            timeout_sec=45.0,
            follow_redirects=True,
        )
        if resp.status_code == 404:
            list_resp = await self._request_with_retry(
                "GET",
                f"{self.file_download_url}/list/{clean_id}",
                headers=headers,
                timeout_sec=20.0,
            )
            if list_resp.status_code in (401, 403):
                raise GridApiError(f"GRID File Download authentication failed (HTTP {list_resp.status_code}).")
            if list_resp.status_code >= 400:
                raise GridApiError(f"GRID File Download list error (HTTP {list_resp.status_code}).")
            try:
                list_payload = list_resp.json()
            except ValueError as exc:
                raise GridApiError("GRID File Download list returned invalid JSON.") from exc
            if not isinstance(list_payload, dict):
                raise GridApiError("GRID File Download list returned unexpected payload type.")
            files = list_payload.get("files", [])
            if not isinstance(files, list) or not files:
                raise GridApiError(f"No GRID event files found for series '{clean_id}'.")
            jsonl_file = next(
                (f for f in files if isinstance(f, dict) and "events" in str(f.get("id", "")).lower()),
                files[0] if isinstance(files[0], dict) else None,
            )
            if not jsonl_file or not jsonl_file.get("fullURL"):
                raise GridApiError(f"No downloadable JSONL URL found for series '{clean_id}'.")
            resp = await self._request_with_retry(
                "GET",
                str(jsonl_file["fullURL"]),
                headers=headers,
                timeout_sec=45.0,
                follow_redirects=True,
            )

        if resp.status_code in (401, 403):
            raise GridApiError(f"GRID File Download authentication failed (HTTP {resp.status_code}).")
        if resp.status_code >= 400:
            raise GridApiError(f"GRID File Download returned HTTP {resp.status_code}.")

        try:
            text = decode_jsonl_payload(resp.content)
            parsed = parse_grid_jsonl_lines(
                text.splitlines(),
                source_file=f"grid_{clean_id}.jsonl",
                is_synthetic=False,
                data_source=f"Official GRID File Download API (series {clean_id})",
            )
        except JsonlParseError as exc:
            raise GridApiError(
                f"GRID downloaded archive for series '{clean_id}' could not be parsed: {exc}"
            ) from exc
        if parsed.series_id == "unknown-series":
            parsed.series_id = clean_id
        return parsed
