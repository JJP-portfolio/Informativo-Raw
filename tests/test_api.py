"""
Tests for the noticias-raw API (`api.py`) using FastAPI's TestClient.

Covers:
- Health endpoint
- Listing articles (default, filtered, paginated, specific fields)
- Getting a specific article by ID
- Listing sources
- Providing statistics
- Error handling for invalid requests
"""

import json
from datetime import datetime
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import informativo_raw.api as api_module
from informativo_raw.api import app
from informativo_raw.storage.sqlite_store import SqliteStore  # Needed for mocking


# --- Mocking Setup ---
# We need to mock SqliteStore to control its behavior during tests.
# The SqliteStore.__init__ creates the DB file, which might be slow
# and create side effects. We'll mock the class itself.

@pytest.fixture
def mock_sqlite_store(monkeypatch):
    """Mocks SqliteStore to return a mock instance with controlled data."""
    mock_store_instance = MagicMock(spec=SqliteStore)

    # --- Mock data for store methods ---
    mock_articles = [
        {
            "id": 1, "source": "NA", "title": "Article 1 Title",
            "url": "http://example.com/1", "preview": "Preview 1",
            "category": "POL", "author": "Author A",
            "published_at": "2023-01-01 10:00:00", "scraped_at": "2023-01-01 10:05:00",
            "classification": json.dumps({"geo": "AR", "topic": "POL"})
        },
        {
            "id": 2, "source": "AP", "title": "Article 2 Title",
            "url": "http://example.com/2", "preview": "",
            "category": "ECO", "author": "Author B",
            "published_at": "2023-01-02 11:00:00", "scraped_at": "2023-01-02 11:05:00",
            "classification": json.dumps({"geo": "AR", "topic": "ECO"})
        },
        {
            "id": 3, "source": "INTERNAT", "title": "Article 3 Title",
            "url": "http://example.com/3", "preview": "Preview 3",
            "category": "INT", "author": "Author C",
            "published_at": "2023-01-03 12:00:00", "scraped_at": "2023-01-03 12:05:00",
            "classification": json.dumps({"geo": "INT", "topic": "INT"})
        }
    ]
    mock_store_instance.get_articles.return_value = mock_articles
    mock_store_instance.count.return_value = len(mock_articles)
    mock_store_instance.get_articles_by_ids.side_effect = lambda ids, fields: [a for a in mock_articles if a["id"] in ids]

    FIELD_SETS = {
        "minimal": {"id", "source", "title", "scraped_at"},
        "standard": {"id", "source", "title", "preview", "category", "published_at", "scraped_at"},
        "full": set(mock_articles[0].keys()),
    }

    def custom_get_articles(**kwargs):
        filtered_arts = mock_articles
        if kwargs.get("source"):
            filtered_arts = [a for a in filtered_arts if a["source"] == kwargs["source"]]
        if kwargs.get("group"):
            mock_source_groups = {"NA": "mainstream", "AP": "mainstream", "INTERNAT": "international"}
            filtered_arts = [a for a in filtered_arts if mock_source_groups.get(a["source"]) == kwargs["group"]]
        if kwargs.get("min_preview") is not None:
            filtered_arts = [a for a in filtered_arts if len(a.get("preview", "")) >= kwargs["min_preview"]]
        if kwargs.get("search"):
            term = kwargs["search"].lower()
            filtered_arts = [a for a in filtered_arts if term in (a.get("title", "") + " " + a.get("preview", "")).lower()]

        fields = kwargs.get("fields", "full")
        allowed = FIELD_SETS.get(fields, set(mock_articles[0].keys()))
        filtered_arts = [{k: a[k] for k in allowed if k in a} for a in filtered_arts]

        limit = kwargs.get("limit", 20)
        offset = kwargs.get("offset", 0)
        return filtered_arts[offset : offset + limit]

    mock_store_instance.get_articles.side_effect = custom_get_articles
    mock_store_instance.count.side_effect = lambda source: len([a for a in mock_articles if source is None or a["source"] == source])

    monkeypatch.setattr(
        'informativo_raw.api.SqliteStore',
        MagicMock(return_value=mock_store_instance),
    )
    monkeypatch.setattr(api_module, "store", mock_store_instance)
    return mock_store_instance


# --- Test Cases ---

class TestHealthEndpoint:
    def test_health_returns_ok(self):
        client = TestClient(app)
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "noticias-raw"


class TestListArticlesEndpoint:
    def test_list_articles_default(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert data["limit"] == 20
        assert data["offset"] == 0
        assert len(data["articles"]) == 3
        mock_sqlite_store.get_articles.assert_called_once_with(source=None, limit=20, offset=0, fields='standard')

    def test_list_articles_with_source_filter(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles?source=NA")
        assert response.status_code == 200
        data = response.json()
        assert len(data["articles"]) == 1
        assert data["articles"][0]["source"] == "NA"
        mock_sqlite_store.get_articles.assert_called_once_with(source="NA", limit=20, offset=0, fields='standard')

    def test_list_articles_with_limit_offset(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles?limit=2&offset=1")
        assert response.status_code == 200
        data = response.json()
        assert len(data["articles"]) == 2
        assert data["limit"] == 2
        assert data["offset"] == 1
        mock_sqlite_store.get_articles.assert_called_once_with(source=None, limit=2, offset=1, fields='standard')

    def test_list_articles_with_fields(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles?fields=minimal")
        assert response.status_code == 200
        data = response.json()
        assert len(data["articles"]) == 3
        assert "preview" not in data["articles"][0] # minimal should not have preview
        mock_sqlite_store.get_articles.assert_called_once_with(source=None, limit=20, offset=0, fields='minimal')

    def test_list_articles_invalid_fields(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles?fields=invalid_field")
        assert response.status_code == 200
        data = response.json()
        assert data["fields"] == "standard" # Should default to standard
        mock_sqlite_store.get_articles.assert_called_once_with(source=None, limit=20, offset=0, fields='standard')

    def test_list_articles_unknown_params_ignored(self, mock_sqlite_store):
        """Parámetros no soportados son ignorados por FastAPI."""
        client = TestClient(app)
        response = client.get("/api/v1/articles?search=article+1&group=international&min-preview=10")
        assert response.status_code == 200
        # La API solo pasa source/limit/offset/fields al store
        mock_sqlite_store.get_articles.assert_called_once_with(source=None, limit=20, offset=0, fields='standard')


class TestGetArticleEndpoint:
    def test_get_article_success(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles/1")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == 1
        assert data["title"] == "Article 1 Title"
        mock_sqlite_store.get_articles_by_ids.assert_called_once_with([1], fields="full")

    def test_get_article_not_found(self, mock_sqlite_store):
        client = TestClient(app)
        response = client.get("/api/v1/articles/9999")
        assert response.status_code == 404
        assert response.json() == {"detail": "Article not found"}
        mock_sqlite_store.get_articles_by_ids.assert_called_once_with([9999], fields="full")


class TestListSourcesEndpoint:
    def test_list_sources_returns_data(self, temp_store, make_article, monkeypatch):
        monkeypatch.setattr(api_module, "store", temp_store)
        monkeypatch.setattr(api_module, "DB_PATH", temp_store.db_path)

        temp_store.save_article(make_article(source="NA", url="https://ejemplo.test/na-1"))
        temp_store.save_article(make_article(source="NA", url="https://ejemplo.test/na-2"))
        temp_store.save_article(make_article(source="AP", url="https://ejemplo.test/ap-1"))

        client = TestClient(app)
        response = client.get("/api/v1/sources")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["sources"]) == 2
        assert data["sources"][0]["source"] == "NA"
        assert data["sources"][0]["count"] == 2
        assert data["sources"][0]["last"] == temp_store.last_scrape_time("NA")
        datetime.fromisoformat(data["sources"][0]["last"])
        assert data["sources"][1]["source"] == "AP"
        assert data["sources"][1]["count"] == 1
        assert data["sources"][1]["last"] == temp_store.last_scrape_time("AP")


class TestGetStatsEndpoint:
    def test_get_stats_returns_data(self, temp_store, make_article, monkeypatch):
        monkeypatch.setattr(api_module, "store", temp_store)
        monkeypatch.setattr(api_module, "DB_PATH", temp_store.db_path)

        long_preview = "Resumen informativo suficientemente largo para superar los cincuenta caracteres."
        temp_store.save_article(
            make_article(source="NA", url="https://ejemplo.test/stats-1", preview=long_preview)
        )
        temp_store.save_article(
            make_article(source="NA", url="https://ejemplo.test/stats-2", preview="corto")
        )
        temp_store.save_article(
            make_article(source="AP", url="https://ejemplo.test/stats-3", preview=long_preview)
        )
        temp_store.update_classification(1, {"geo": "AR", "topic": "POL"})

        client = TestClient(app)
        response = client.get("/api/v1/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["total_articles"] == 3
        assert data["with_preview"] == 2
        assert data["with_classification"] == 1
        assert data["sources"] == 2
        assert data["coverage_pct"] == pytest.approx(66.7)
