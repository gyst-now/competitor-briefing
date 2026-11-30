from research.search import is_retryable, search


class AuthError(Exception):
    def __init__(self):
        super().__init__("unauthorized")
        self.status_code = 401


class ServerError(Exception):
    def __init__(self):
        super().__init__("unavailable")
        self.status_code = 503


def test_retries_once_then_returns_hits(monkeypatch):
    calls = {"n": 0}

    class FakeClient:
        def __init__(self, api_key):
            self.api_key = api_key

        def search(self, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise TimeoutError("timed out")
            return {
                "results": [
                    {"title": "Notion", "url": "https://www.notion.com", "content": "A workspace."}
                ]
            }

    monkeypatch.setattr("research.search.TavilyClient", FakeClient)
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    result = search("Notion competitors")
    assert calls["n"] == 2
    assert result["attempts"] == 2
    assert result["error"] is None
    assert result["hits"][0]["url"] == "https://www.notion.com"


def test_does_not_retry_an_auth_error(monkeypatch):
    calls = {"n": 0}

    class FakeClient:
        def __init__(self, api_key):
            pass

        def search(self, **kwargs):
            calls["n"] += 1
            raise AuthError()

    monkeypatch.setattr("research.search.TavilyClient", FakeClient)
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    result = search("Notion competitors")
    assert calls["n"] == 1
    assert result["hits"] == []
    assert result["attempts"] == 1
    assert result["error"]


def test_returns_error_after_two_server_failures(monkeypatch):
    calls = {"n": 0}

    class FakeClient:
        def __init__(self, api_key):
            pass

        def search(self, **kwargs):
            calls["n"] += 1
            raise ServerError()

    monkeypatch.setattr("research.search.TavilyClient", FakeClient)
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    result = search("Notion competitors")
    assert calls["n"] == 2
    assert result["attempts"] == 2
    assert result["hits"] == []
    assert is_retryable(ServerError())
    assert not is_retryable(AuthError())


def test_empty_results_are_not_an_error(monkeypatch):
    class FakeClient:
        def __init__(self, api_key):
            pass

        def search(self, **kwargs):
            return {"results": []}

    monkeypatch.setattr("research.search.TavilyClient", FakeClient)
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    result = search("definitely-not-a-company-xyz")
    assert result["hits"] == []
    assert result["error"] is None
    assert result["attempts"] == 1
