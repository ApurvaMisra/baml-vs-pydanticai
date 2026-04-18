from unittest.mock import MagicMock, patch

from BAML_example.agent import run_agent


class _Action:
    """Lightweight stand-in for BAML's generated Action classes."""
    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


def _reply(text: str):
    return _Action(
        action_type="reply_to_user",
        answer=text,
        citations=[],
        confidence="high",
    )


def _think(t: str):
    return _Action(action_type="think", thought=t)


def test_agent_stops_when_reply_to_user_returned():
    fake_client = MagicMock()
    fake_client.Chat.side_effect = [
        _think("I already know this."),
        _reply("42"),
    ]

    result = run_agent(
        user_question="What is the answer?",
        client=fake_client,
        approver=lambda _: True,  # not used in this path
    )

    assert result.answer == "42"
    assert fake_client.Chat.call_count == 2


def test_agent_rejects_db_query_when_approver_denies():
    fake_client = MagicMock()
    fake_client.Chat.side_effect = [
        _Action(action_type="query_internal_db", topic="product", rationale="curious"),
        _reply("Could not access internal data."),
    ]
    approver = MagicMock(return_value=False)

    with patch("BAML_example.agent.query_internal_db") as db:
        run_agent(
            user_question="What did Q1 retro say?",
            client=fake_client,
            approver=approver,
        )

    approver.assert_called_once()
    db.assert_not_called()


def test_agent_runs_db_query_when_approver_accepts():
    fake_client = MagicMock()
    fake_client.Chat.side_effect = [
        _Action(action_type="query_internal_db", topic="product", rationale="curious"),
        _reply("Done."),
    ]
    approver = MagicMock(return_value=True)

    with patch("BAML_example.agent.query_internal_db", return_value=[]) as db:
        run_agent(
            user_question="What did Q1 retro say?",
            client=fake_client,
            approver=approver,
        )

    db.assert_called_once_with(topic="product")
