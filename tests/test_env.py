"""Offline tests for environment checks (fake Hub API; no network, no tokens)."""

from __future__ import annotations

from ch2tr.utils.env import GATED_REPOS, gated_access_status


class _FakeApi:
    def __init__(self, denied: set[str]) -> None:
        self.denied = denied
        self.calls: list[tuple[str, str | None]] = []

    def auth_check(self, repo_id: str, repo_type: str | None = None) -> None:
        self.calls.append((repo_id, repo_type))
        if repo_id in self.denied:
            raise PermissionError("terms not accepted")


def test_gated_access_checks_flores_and_cometkiwi_with_auth_check() -> None:
    api = _FakeApi(denied={"Unbabel/wmt22-cometkiwi-da"})
    status = gated_access_status(api)
    assert api.calls == list(GATED_REPOS)
    assert status["openlanguagedata/flores_plus"] == "accessible"
    assert status["Unbabel/wmt22-cometkiwi-da"].startswith("blocked")
    assert ("openlanguagedata/flores_plus", "dataset") in GATED_REPOS
