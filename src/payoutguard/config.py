"""Settings from environment variables. Secrets are never printed."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

_PLACEHOLDERS = {"", "changeme", "change_me", "your-token-here", "xxx", "todo"}


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


@dataclass(frozen=True)
class Settings:
    webhook_url: str | None = None
    eval_webhook_url: str | None = None
    starrocks_host: str = "127.0.0.1"
    starrocks_port: int = 9030
    starrocks_user: str = "payoutguard_ro"
    _webhook_token: str | None = field(default=None, repr=False)
    _api_token: str | None = field(default=None, repr=False)
    _eval_webhook_token: str | None = field(default=None, repr=False)
    _starrocks_password: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        return cls(
            webhook_url=_clean(env.get("TASKADE_WEBHOOK_URL")),
            eval_webhook_url=_clean(env.get("TASKADE_EVAL_WEBHOOK_URL")),
            starrocks_host=_clean(env.get("STARROCKS_HOST")) or "127.0.0.1",
            starrocks_port=int(env.get("STARROCKS_PORT") or 9030),
            starrocks_user=_clean(env.get("STARROCKS_USER")) or "payoutguard_ro",
            _webhook_token=_clean(env.get("TASKADE_WEBHOOK_TOKEN")),
            _api_token=_clean(env.get("TASKADE_API_TOKEN")),
            _eval_webhook_token=_clean(env.get("TASKADE_EVAL_WEBHOOK_TOKEN")),
            _starrocks_password=_clean(env.get("STARROCKS_PASSWORD")),
        )

    @property
    def has_webhook_token(self) -> bool:
        return bool(self._webhook_token) and self._webhook_token.lower() not in _PLACEHOLDERS

    @property
    def starrocks_password(self) -> str | None:
        return self._starrocks_password

    def webhook_auth_header(self) -> dict[str, str]:
        if not self.has_webhook_token:
            raise RuntimeError("TASKADE_WEBHOOK_TOKEN is not set")
        return {"Authorization": f"Bearer {self._webhook_token}"}

    def eval_webhook_auth_header(self) -> dict[str, str]:
        tok = self._eval_webhook_token
        if not tok or tok.lower() in _PLACEHOLDERS:
            raise RuntimeError("TASKADE_EVAL_WEBHOOK_TOKEN is not set")
        return {"Authorization": f"Bearer {tok}"}

    @property
    def has_api_token(self) -> bool:
        return bool(self._api_token) and self._api_token.lower() not in _PLACEHOLDERS

    def api_auth_header(self) -> dict[str, str]:
        if not self.has_api_token:
            raise RuntimeError("TASKADE_API_TOKEN is not set")
        return {"Authorization": f"Bearer {self._api_token}"}

    def __str__(self) -> str:
        token = "set" if self.has_webhook_token else "not set"
        return (
            f"Settings(webhook_url={self.webhook_url}, webhook_token={token}, "
            f"starrocks={self.starrocks_host})"
        )
