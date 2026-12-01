"""#167 — the session retry middleware must actually be registered in production.

The bug: `setup_session_retry` existed, had tests, and was documented in
CLAUDE.md as "Layer 1 — covers all bot.* calls automatically". It was never
called from production code, so every `bot.*` call ran with zero retries and a
`ConnectionResetError` propagated on the first attempt.

`setup_session_retry` is now called from `main.py:_on_startup_setup_bot`. These
tests pin the wiring so it cannot silently regress — which is exactly how it
survived unnoticed.
"""

import ast
from pathlib import Path

from aiogram import Bot
from aiogram.client.session.middlewares.manager import RequestMiddlewareManager

MAIN_PY = Path(__file__).resolve().parents[2] / "src" / "app" / "main.py"


def _make_bot() -> Bot:
    bot = Bot(token="123:abc")
    return bot


def test_setup_session_retry_registers_middleware():
    """Registration actually lands in the manager, and the self-check passes."""
    from src.app.common.bot import setup_session_retry

    bot = _make_bot()
    bot.session.middleware = RequestMiddlewareManager()

    setup_session_retry(bot)

    assert bot.session.middleware._middlewares, (
        "no middleware registered — the self-check in setup_session_retry "
        "should have raised before this assert"
    )


def test_setup_session_retry_raises_when_registration_does_not_take():
    """The self-check must bite: a manager that swallows registration must not
    pass silently. This is the failure mode that hid the bug for months."""
    from src.app.common.bot import setup_session_retry

    bot = _make_bot()

    class _NoOpManager(RequestMiddlewareManager):
        def __call__(self, *args, **kwargs):
            return lambda fn: fn  # pretend to register, register nothing

    bot.session.middleware = _NoOpManager()

    import pytest

    with pytest.raises(RuntimeError, match="did not take effect"):
        setup_session_retry(bot)


def test_main_startup_calls_setup_session_retry():
    """Static check on main.py: the startup hook must call it.

    AST rather than import, so the test does not need BOT_TOKEN or a live webhook
    and stays a true unit test.
    """
    tree = ast.parse(MAIN_PY.read_text(encoding="utf-8"))

    startup_fn = None
    for node in ast.walk(tree):
        if isinstance(node, ast.AsyncFunctionDef) and node.name == (
            "_on_startup_setup_bot"
        ):
            startup_fn = node
            break

    assert startup_fn is not None, "_on_startup_setup_bot not found in main.py"

    calls = [
        n.func.id
        for n in ast.walk(startup_fn)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "setup_session_retry" in calls, (
        "main.py:_on_startup_setup_bot no longer calls setup_session_retry — "
        "the Layer-1 retry would be dead again (see #167)"
    )
