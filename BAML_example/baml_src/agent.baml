function Chat(messages: Message[], tool_results: ToolResult[]) -> Action {
  client OpenAIClient
  prompt #"
    You are a research assistant. Choose the NEXT action to take.

    You have these tools:
    - search_web(query): Search the public web (use for general knowledge, current events).
    - query_internal_db(topic): Query the internal company research database. Valid topics: product, competitors, customers, infra. REQUIRES HUMAN APPROVAL.
    - think(thought): Record a reasoning step before acting.
    - reply_to_user(answer, citations, confidence): Final answer. Use only when you have enough information.

    Rules:
    - Always cite sources when replying.
    - Use query_internal_db only when the user is asking about internal/company matters.
    - Stop and reply_to_user when you have enough — do not over-research.

    Conversation so far:
    {% for m in messages %}
    {{ m.role }}: {{ m.content }}
    {% endfor %}

    Prior tool results:
    {% for r in tool_results %}
    [{{ r.tool_name }}({{ r.input }})] → {{ r.output }}
    {% endfor %}

    Return a single Action.

    {{ ctx.output_format }}
  "#
}
