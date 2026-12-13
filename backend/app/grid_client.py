from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx

from .jsonl_parser import decode_jsonl_payload, parse_grid_jsonl_lines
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
    """Raised when GRID API calls fail or lack valid authorization."""


class GridClient:
    """Official GRID Central Data, Series State GraphQL & File Download REST API client."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        central_data_url: str = DEFAULT_CENTRAL_DATA_URL,
        series_state_url: str = DEFAULT_SERIES_STATE_URL,
        file_download_url: str = DEFAULT_FILE_DOWNLOAD_URL,
    ) -> None:
        self.api_key = (api_key or os.getenv("GRID_API_KEY") or "").strip()
        self.central_data_url = central_data_url.rstrip("/")
        self.series_state_url = series_state_url.rstrip("/")
        self.file_download_url = file_download_url.rstrip("/")

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise GridApiError(
                "No GRID API key provided. Enter your free hackathon GRID API key or use the built-in pro JSONL datasets."
            )
        return {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
        }

    async def discover_lol_title_id(self) -> str:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                self.central_data_url,
                headers=self._headers(),
                json={"query": TITLES_QUERY},
            )
        if resp.status_code >= 400:
            raise GridApiError(f"GRID Central Data HTTP {resp.status_code}: {resp.text[:250]}")
        payload = resp.json()
        if payload.get("errors"):
            raise GridApiError(f"GRID GraphQL error: {payload['errors']}")
        for title in payload.get("data", {}).get("titles", []):
            name = (title.get("name") or "").lower()
            if "league of legends" in name or name == "lol":
                return str(title["id"])
        return "3"

    async def list_recent_lol_series(self, first: int = 15) -> List[Dict[str, Any]]:
        title_id = await self.discover_lol_title_id()
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                self.central_data_url,
                headers=self._headers(),
                json={
                    "query": LOL_SERIES_QUERY,
                    "variables": {"first": first, "titleId": title_id},
                },
            )
        if resp.status_code >= 400:
            raise GridApiError(f"GRID Central Data HTTP {resp.status_code}: {resp.text[:250]}")
        payload = resp.json()
        if payload.get("errors"):
            raise GridApiError(f"GRID GraphQL error: {payload['errors']}")
        edges = payload.get("data", {}).get("allSeries", {}).get("edges", [])
        results: List[Dict[str, Any]] = []
        for edge in edges:
            node = edge.get("node") or {}
            teams = [
                (t.get("baseInfo") or {}).get("name", "Unknown")
                for t in (node.get("teams") or [])
            ]
            results.append(
                {
                    "series_id": str(node.get("id", "")),
                    "scheduled": node.get("startTimeScheduled"),
                    "format": (node.get("format") or {}).get("name", "Bo3"),
                    "tournament": (node.get("tournament") or {}).get("name", "Pro Series"),
                    "teams": teams,
                }
            )
        return results

    async def fetch_series_state(self, series_id: str) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                self.series_state_url,
                headers=self._headers(),
                json={"query": SERIES_STATE_QUERY, "variables": {"id": series_id}},
            )
        if resp.status_code >= 400:
            raise GridApiError(f"GRID Series State HTTP {resp.status_code}: {resp.text[:250]}")
        payload = resp.json()
        if payload.get("errors"):
            raise GridApiError(f"GRID Series State GraphQL error: {payload['errors']}")
        return payload.get("data", {}).get("seriesState") or {}

    async def download_and_parse_series(self, series_id: str) -> ParsedSeries:
        headers = {"x-api-key": self.api_key}
        if not self.api_key:
            raise GridApiError(
                "No GRID API key provided. Enter your free hackathon GRID API key or upload a .jsonl file."
            )

        events_url = f"{self.file_download_url}/events/grid/series/{series_id}"
        async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
            resp = await client.get(events_url, headers=headers)
            if resp.status_code == 404:
                list_resp = await client.get(
                    f"{self.file_download_url}/list/{series_id}", headers=headers
                )
                if list_resp.status_code >= 400:
                    raise GridApiError(
                        f"GRID File Download error ({list_resp.status_code}): {list_resp.text[:250]}"
                    )
                files = list_resp.json().get("files", [])
                jsonl_file = next(
                    (f for f in files if "events" in str(f.get("id", "")).lower()),
                    files[0] if files else None,
                )
                if not jsonl_file or not jsonl_file.get("fullURL"):
                    raise GridApiError(f"No GRID event JSONL file available for series {series_id}.")
                resp = await client.get(jsonl_file["fullURL"], headers=headers)

        if resp.status_code >= 400:
            raise GridApiError(f"GRID File Download HTTP {resp.status_code}: {resp.text[:250]}")

        text = decode_jsonl_payload(resp.content)
        parsed = parse_grid_jsonl_lines(text.splitlines(), source_file=f"grid_{series_id}.jsonl")
        if parsed.series_id == "unknown-series":
            parsed.series_id = series_id
        return parsed
