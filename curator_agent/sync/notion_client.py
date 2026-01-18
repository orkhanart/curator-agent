"""Notion API wrapper for Curator Agent."""

from datetime import datetime
from typing import Any, Optional

from notion_client import Client
from notion_client.errors import APIResponseError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from curator_agent.config import get_config
from curator_agent.core.exceptions import RateLimitError, SyncError
from curator_agent.core.logging_config import get_logger

logger = get_logger("sync.notion_client")

# Pagination limits
DEFAULT_PAGE_SIZE = 100
MAX_RESULTS = 1000  # Reasonable limit to prevent runaway queries


class NotionClient:
    """Wrapper around the Notion API client."""

    def __init__(self):
        config = get_config()
        api_key = config.get_api_key("notion")
        if not api_key:
            logger.error("Notion API key not configured")
            raise ValueError("Notion API key not configured")

        self.client = Client(auth=api_key)
        self.config = config.notion
        logger.info("Notion client initialized")

    # Database operations

    @retry(
        retry=retry_if_exception_type(APIResponseError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        before_sleep=lambda retry_state: logger.warning(
            "Retrying database query after error, attempt %d",
            retry_state.attempt_number,
        ),
        reraise=True,
    )
    def query_database(
        self,
        database_id: str,
        filter_obj: Optional[dict] = None,
        sorts: Optional[list] = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        max_results: int = MAX_RESULTS,
    ) -> list[dict]:
        """Query a Notion database with pagination limits.

        Args:
            database_id: Database ID
            filter_obj: Optional filter object
            sorts: Optional sort configuration
            page_size: Number of results per page (max 100)
            max_results: Maximum total results to fetch (default 1000)

        Returns:
            List of page objects

        Raises:
            RateLimitError: If rate limited after retries
            SyncError: If query fails after retries
        """
        logger.debug(
            "Querying database",
            extra={"extra_data": {"database_id": database_id, "max_results": max_results}},
        )
        query_params = {
            "database_id": database_id,
            "page_size": min(page_size, 100),  # Notion max is 100
        }

        if filter_obj:
            query_params["filter"] = filter_obj
        if sorts:
            query_params["sorts"] = sorts

        results = []
        has_more = True
        start_cursor = None

        try:
            while has_more and len(results) < max_results:
                if start_cursor:
                    query_params["start_cursor"] = start_cursor

                # Adjust page_size for final page if needed
                remaining = max_results - len(results)
                if remaining < query_params["page_size"]:
                    query_params["page_size"] = remaining

                response = self.client.databases.query(**query_params)
                results.extend(response["results"])
                has_more = response.get("has_more", False)
                start_cursor = response.get("next_cursor")

            # Warn if we hit the limit
            if len(results) >= max_results and has_more:
                logger.warning(
                    "Query hit max_results limit (%d). Some items may be missing.",
                    max_results,
                    extra={
                        "extra_data": {
                            "database_id": database_id,
                            "max_results": max_results,
                            "has_more": True,
                        }
                    },
                )

        except APIResponseError as e:
            if e.status == 429:
                logger.error("Rate limited by Notion API")
                raise RateLimitError("Notion API rate limit exceeded") from e
            raise SyncError(f"Notion API error: {e.code}") from e

        logger.info(
            "Database query complete",
            extra={
                "extra_data": {
                    "database_id": database_id,
                    "result_count": len(results),
                    "hit_limit": len(results) >= max_results,
                }
            },
        )
        return results

    @retry(
        retry=retry_if_exception_type(APIResponseError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        before_sleep=lambda retry_state: logger.warning(
            "Retrying page creation after error, attempt %d",
            retry_state.attempt_number,
        ),
        reraise=True,
    )
    def create_page(
        self,
        database_id: str,
        properties: dict,
        children: Optional[list] = None,
    ) -> dict:
        """Create a page in a database with retry logic.

        Args:
            database_id: Parent database ID
            properties: Page properties
            children: Optional content blocks

        Returns:
            Created page object

        Raises:
            RateLimitError: If rate limited after retries
            SyncError: If creation fails after retries
        """
        logger.debug("Creating page in database", extra={"extra_data": {"database_id": database_id}})
        page_data = {
            "parent": {"database_id": database_id},
            "properties": properties,
        }

        if children:
            page_data["children"] = children

        try:
            result = self.client.pages.create(**page_data)
            logger.info(
                "Page created",
                extra={"extra_data": {"database_id": database_id, "page_id": result.get("id")}},
            )
            return result
        except APIResponseError as e:
            if e.status == 429:
                logger.error("Rate limited by Notion API")
                raise RateLimitError("Notion API rate limit exceeded") from e
            raise SyncError(f"Failed to create page: {e.code}") from e

    @retry(
        retry=retry_if_exception_type(APIResponseError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        before_sleep=lambda retry_state: logger.warning(
            "Retrying page update after error, attempt %d",
            retry_state.attempt_number,
        ),
        reraise=True,
    )
    def update_page(
        self,
        page_id: str,
        properties: dict,
    ) -> dict:
        """Update a page's properties with retry logic.

        Args:
            page_id: Page ID to update
            properties: Properties to update

        Returns:
            Updated page object

        Raises:
            RateLimitError: If rate limited after retries
            SyncError: If update fails after retries
        """
        logger.debug("Updating page", extra={"extra_data": {"page_id": page_id}})
        try:
            result = self.client.pages.update(page_id=page_id, properties=properties)
            logger.info("Page updated", extra={"extra_data": {"page_id": page_id}})
            return result
        except APIResponseError as e:
            if e.status == 429:
                logger.error("Rate limited by Notion API")
                raise RateLimitError("Notion API rate limit exceeded") from e
            raise SyncError(f"Failed to update page: {e.code}") from e

    def get_page(self, page_id: str) -> dict:
        """Get a page by ID.

        Args:
            page_id: Page ID

        Returns:
            Page object
        """
        return self.client.pages.retrieve(page_id=page_id)

    # Property helpers

    @staticmethod
    def title(text: str) -> dict:
        """Create a title property value."""
        return {"title": [{"text": {"content": text}}]}

    @staticmethod
    def rich_text(text: str) -> dict:
        """Create a rich text property value."""
        return {"rich_text": [{"text": {"content": text}}]}

    @staticmethod
    def number(value: float) -> dict:
        """Create a number property value."""
        return {"number": value}

    @staticmethod
    def select(name: str) -> dict:
        """Create a select property value."""
        return {"select": {"name": name}}

    @staticmethod
    def multi_select(names: list[str]) -> dict:
        """Create a multi-select property value."""
        return {"multi_select": [{"name": name} for name in names]}

    @staticmethod
    def date(
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> dict:
        """Create a date property value."""
        date_obj = {}
        if start:
            date_obj["start"] = start.strftime("%Y-%m-%d")
        if end:
            date_obj["end"] = end.strftime("%Y-%m-%d")
        return {"date": date_obj if date_obj else None}

    @staticmethod
    def url(url: str) -> dict:
        """Create a URL property value."""
        return {"url": url}

    @staticmethod
    def checkbox(checked: bool) -> dict:
        """Create a checkbox property value."""
        return {"checkbox": checked}

    # Property extraction helpers

    @staticmethod
    def get_title(page: dict, property_name: str = "Name") -> str:
        """Extract title from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        title_list = prop.get("title", [])
        if title_list:
            return title_list[0].get("text", {}).get("content", "")
        return ""

    @staticmethod
    def get_rich_text(page: dict, property_name: str) -> str:
        """Extract rich text from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        rich_text_list = prop.get("rich_text", [])
        if rich_text_list:
            return rich_text_list[0].get("text", {}).get("content", "")
        return ""

    @staticmethod
    def get_select(page: dict, property_name: str) -> Optional[str]:
        """Extract select value from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        select_obj = prop.get("select")
        if select_obj:
            return select_obj.get("name")
        return None

    @staticmethod
    def get_multi_select(page: dict, property_name: str) -> list[str]:
        """Extract multi-select values from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        multi_select = prop.get("multi_select", [])
        return [item.get("name", "") for item in multi_select]

    @staticmethod
    def get_number(page: dict, property_name: str) -> Optional[float]:
        """Extract number from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        return prop.get("number")

    @staticmethod
    def get_date(page: dict, property_name: str) -> Optional[str]:
        """Extract date start from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        date_obj = prop.get("date")
        if date_obj:
            return date_obj.get("start")
        return None

    @staticmethod
    def get_url(page: dict, property_name: str) -> Optional[str]:
        """Extract URL from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        return prop.get("url")

    @staticmethod
    def get_checkbox(page: dict, property_name: str) -> bool:
        """Extract checkbox value from a page."""
        prop = page.get("properties", {}).get(property_name, {})
        return prop.get("checkbox", False)
