import asyncio

from temporalio import workflow
from temporalio.client import Client
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    from pydantic_ai import DeferredToolRequests, DeferredToolResults
    from pydantic_ai.durable_exec.temporal import (
        PydanticAIPlugin,
        PydanticAIWorkflow,
        TemporalAgent,
    )
    from pydantic_example.agent import build_agent
    from pydantic_example.models import FinalAnswer

TASK_QUEUE = "pydantic-deep-research"

_temporal_agent: "TemporalAgent" = None  # type: ignore[assignment]


def _get_temporal_agent() -> "TemporalAgent":
    """Lazily construct the TemporalAgent to avoid OpenAI client init at import time."""
    global _temporal_agent
    if _temporal_agent is None:
        _temporal_agent = TemporalAgent(build_agent())
    return _temporal_agent


# Sentinel used only to satisfy PydanticAIWorkflow's __pydantic_ai_agents__ class attribute
# at class-definition time without triggering model-client construction.
# The actual agent used at runtime is always _get_temporal_agent().
_AGENTS_PLACEHOLDER: list = []


@workflow.defn
class ResearchWorkflow(PydanticAIWorkflow):
    __pydantic_ai_agents__ = _AGENTS_PLACEHOLDER  # type: ignore[assignment]

    def __init__(self):
        self._approval: bool | None = None
        self._pending_proposal: str | None = None

    @workflow.signal
    def resolve_approval(self, approved: bool) -> None:
        self._approval = approved
        self._pending_proposal = None

    @workflow.query
    def pending_proposal(self) -> str | None:
        return self._pending_proposal

    @workflow.run
    async def run(self, question: str) -> dict:
        agent = _get_temporal_agent()
        result = await agent.run(question)

        while isinstance(result.output, DeferredToolRequests):
            deferred: DeferredToolRequests = result.output
            decisions = DeferredToolResults()
            for call in deferred.approvals:
                self._approval = None
                self._pending_proposal = f"{call.tool_name}({call.args})"
                workflow.logger.info(f"Awaiting approval: {self._pending_proposal}")
                await workflow.wait_condition(lambda: self._approval is not None)
                decisions.approvals[call.tool_call_id] = bool(self._approval)

            result = await agent.run(
                message_history=result.all_messages(),
                deferred_tool_results=decisions,
            )

        answer: FinalAnswer = result.output
        return answer.model_dump()


def _workflow_id(question: str) -> str:
    import hashlib
    return f"pydantic-research-{hashlib.sha1(question.encode()).hexdigest()[:10]}"


async def _approval_prompt_loop(handle):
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
            f"\n[Temporal HITL] Agent proposes: {proposal}\nApprove? [y/N]: ",
        )
        approved = answer.strip().lower() == "y"
        await handle.signal(ResearchWorkflow.resolve_approval, approved)


async def run_via_temporal(question: str):
    if not _AGENTS_PLACEHOLDER:
        _AGENTS_PLACEHOLDER.append(_get_temporal_agent())

    client = await Client.connect("localhost:7233", plugins=[PydanticAIPlugin()])

    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[ResearchWorkflow],
    ):
        handle = await client.start_workflow(
            ResearchWorkflow.run,
            question,
            id=_workflow_id(question),
            task_queue=TASK_QUEUE,
        )
        prompt_task = asyncio.create_task(_approval_prompt_loop(handle))
        try:
            raw = await handle.result()
        finally:
            prompt_task.cancel()

    class _R:
        answer = raw["answer"]
        citations = raw["citations"]
        confidence = raw["confidence"]

    return _R()
