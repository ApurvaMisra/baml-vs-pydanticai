import asyncio
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    from BAML_example.baml_client.sync_client import b as baml_client
    from BAML_example.agent import MAX_TURNS
    from shared.tools import query_internal_db, search_web

TASK_QUEUE = "baml-deep-research"


@activity.defn
async def chat_activity(messages: list[dict], tool_results: list[dict]) -> dict:
    action = baml_client.Chat(messages=messages, tool_results=tool_results)
    return action.model_dump() if hasattr(action, "model_dump") else dict(action)


@activity.defn
async def search_web_activity(query: str) -> str:
    hits = search_web(query)
    return "\n".join(f"{h.title} ({h.url}): {h.snippet}" for h in hits)


@activity.defn
async def query_db_activity(topic: str) -> str:
    docs = query_internal_db(topic=topic)
    return "\n".join(f"{d.id}: {d.title} — {d.body}" for d in docs)


@workflow.defn
class ResearchWorkflow:
    def __init__(self):
        self._approval: bool | None = None
        self._pending_proposal: str | None = None

    @workflow.signal
    def approve_db_query(self, approved: bool) -> None:
        self._approval = approved
        self._pending_proposal = None

    @workflow.query
    def pending_proposal(self) -> str | None:
        return self._pending_proposal

    @workflow.run
    async def run(self, question: str) -> dict:
        messages = [{"role": "user", "content": question}]
        tool_results: list[dict] = []

        for _ in range(MAX_TURNS):
            action = await workflow.execute_activity(
                chat_activity,
                args=[messages, tool_results],
                start_to_close_timeout=timedelta(seconds=60),
            )
            kind = action["action_type"]

            if kind == "search_web":
                out = await workflow.execute_activity(
                    search_web_activity,
                    args=[action["query"]],
                    start_to_close_timeout=timedelta(seconds=30),
                )
                tool_results.append({"tool_name": "search_web", "input": action["query"], "output": out})

            elif kind == "query_internal_db":
                self._approval = None
                self._pending_proposal = f"topic={action['topic']!r} — {action['rationale']}"
                workflow.logger.info(f"Awaiting human approval for DB query: {action['topic']}")
                await workflow.wait_condition(lambda: self._approval is not None)
                if self._approval:
                    out = await workflow.execute_activity(
                        query_db_activity,
                        args=[action["topic"]],
                        start_to_close_timeout=timedelta(seconds=30),
                    )
                else:
                    out = "DENIED by human reviewer"
                tool_results.append({"tool_name": "query_internal_db", "input": action["topic"], "output": out})

            elif kind == "think":
                messages.append({"role": "assistant", "content": f"(thinking) {action['thought']}"})

            elif kind == "reply_to_user":
                return {
                    "answer": action["answer"],
                    "citations": action.get("citations", []),
                    "confidence": action["confidence"],
                }

        return {"answer": "(hit max turns)", "citations": [], "confidence": "low"}


def _workflow_id(question: str) -> str:
    import hashlib
    return f"baml-research-{hashlib.sha1(question.encode()).hexdigest()[:10]}"


async def _approval_prompt_loop(handle):
    """Poll the workflow; when a proposal is pending, ask the human once and signal back."""
    loop = asyncio.get_running_loop()
    already_prompted_for: str | None = None
    while True:
        await asyncio.sleep(1)
        desc = await handle.describe()
        if desc.status.name != "RUNNING":
            return
        proposal = await handle.query(ResearchWorkflow.pending_proposal)
        if proposal is None or proposal == already_prompted_for:
            continue
        already_prompted_for = proposal
        answer = await loop.run_in_executor(
            None,
            input,
            f"\n[Temporal HITL] Agent proposes DB query: {proposal}\nApprove? [y/N]: ",
        )
        approved = answer.strip().lower() == "y"
        await handle.signal(ResearchWorkflow.approve_db_query, approved)


async def _run_worker_and_execute(question: str) -> dict:
    client = await Client.connect("localhost:7233")

    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[ResearchWorkflow],
        activities=[chat_activity, search_web_activity, query_db_activity],
    ):
        handle = await client.start_workflow(
            ResearchWorkflow.run,
            question,
            id=_workflow_id(question),
            task_queue=TASK_QUEUE,
        )
        prompt_task = asyncio.create_task(_approval_prompt_loop(handle))
        try:
            result = await handle.result()
        finally:
            prompt_task.cancel()
        return result


def run_via_temporal(question: str):
    out = asyncio.run(_run_worker_and_execute(question))

    class _R:
        answer = out["answer"]
        citations = out["citations"]
        confidence = out["confidence"]

    return _R()
