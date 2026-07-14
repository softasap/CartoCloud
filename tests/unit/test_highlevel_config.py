"""Unit tests for highlevel_4p1 config parsing (FR-013/SC-006).

Environments are declared PER ACCOUNT (nested under each accounts[] entry's
"environments" key) — not shared across accounts.
"""

import json

import pytest

from src.inventory_shared.config_loader import ConfigError, get_highlevel_environments


def _write_config(tmp_path, data):
    p = tmp_path / "config.json"
    p.write_text(json.dumps(data))
    return p


def _account(name="premai", envs=None, **extra):
    acct = {"id": "000000000000", "name": name, "default": True, "profile": ""}
    acct.update(extra)
    if envs is not None:
        acct["environments"] = envs
    return acct


class TestHighlevelConfig:
    def test_account_without_environments_returns_empty(self, tmp_path):
        p = _write_config(tmp_path, {"accounts": [_account(envs=None)]})
        assert get_highlevel_environments(account_name="premai", config_path=p) == []

    def test_unknown_account_returns_empty(self, tmp_path):
        p = _write_config(tmp_path, {"accounts": [_account(envs=[{"name": "x", "region": "r", "project": "p"}])]})
        assert get_highlevel_environments(account_name="ghost", config_path=p) == []

    def test_parses_environments(self, tmp_path):
        p = _write_config(tmp_path, {"accounts": [_account(envs=[
            {"name": "premapp-prod-eu", "region": "eu-west-1", "project": "premapp"},
            {"name": "premapp-dev", "region": "eu-west-1", "project": "premapp"},
        ])]})
        envs = get_highlevel_environments(account_name="premai", config_path=p)
        assert [e.name for e in envs] == ["premapp-prod-eu", "premapp-dev"]
        assert envs[0].project == "premapp"
        assert envs[0].region == "eu-west-1"

    def test_account_field_comes_from_parent(self, tmp_path):
        """The entry has no `account` field; HighlevelEnvironment.account == parent."""
        p = _write_config(tmp_path, {"accounts": [_account(envs=[
            {"name": "premapp-prod-eu", "region": "eu-west-1", "project": "premapp"},
        ])]})
        envs = get_highlevel_environments(account_name="premai", config_path=p)
        assert envs[0].account == "premai"

    def test_missing_field_raises(self, tmp_path):
        p = _write_config(tmp_path, {"accounts": [_account(envs=[
            {"name": "x", "region": "r"},  # no project
        ])]})
        with pytest.raises(ConfigError, match="project"):
            get_highlevel_environments(account_name="premai", config_path=p)

    def test_duplicate_pair_within_account_raises(self, tmp_path):
        p = _write_config(tmp_path, {"accounts": [_account(envs=[
            {"name": "x", "region": "r", "project": "p"},
            {"name": "x", "region": "r", "project": "p"},
        ])]})
        with pytest.raises(ConfigError, match="duplicate"):
            get_highlevel_environments(account_name="premai", config_path=p)

    def test_same_name_different_project_ok(self, tmp_path):
        p = _write_config(tmp_path, {"accounts": [_account(envs=[
            {"name": "premapp-prod-eu", "region": "r", "project": "p1"},
            {"name": "premapp-prod-eu", "region": "r", "project": "p2"},
        ])]})
        assert len(get_highlevel_environments(account_name="premai", config_path=p)) == 2

    def test_envs_scoped_per_account(self, tmp_path):
        """Two accounts each have premapp-prod-eu; filtering returns only the named account's."""
        p = _write_config(tmp_path, {"accounts": [
            _account("acct1", envs=[{"name": "premapp-prod-eu", "region": "r", "project": "premapp"}]),
            _account("acct2", envs=[{"name": "premapp-prod-eu", "region": "r", "project": "premapp"}]),
        ]})
        only1 = get_highlevel_environments(account_name="acct1", config_path=p)
        assert len(only1) == 1
        assert only1[0].account == "acct1"
        # No filter -> both accounts' envs, each tagged with its parent
        all_envs = get_highlevel_environments(config_path=p)
        assert {e.account for e in all_envs} == {"acct1", "acct2"}
