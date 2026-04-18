class SearchHit {
  title string
  url string
  snippet string
}

class InternalDocHit {
  id string
  title string
  topic string
  body string
}

class Citation {
  source_type "web" | "internal_db"
  url_or_doc_id string
  snippet string
}

class Message {
  role "user" | "assistant" | "system"
  content string
}

class ToolResult {
  tool_name "search_web" | "query_internal_db"
  input string
  output string
}

class SearchWebAction {
  action_type "search_web"
  query string
  rationale string
}

class QueryDbAction {
  action_type "query_internal_db"
  topic string
  rationale string
}

class ThinkAction {
  action_type "think"
  thought string
}

class ReplyToUserAction {
  action_type "reply_to_user"
  answer string
  citations Citation[]
  confidence "high" | "medium" | "low"
}

type Action = SearchWebAction | QueryDbAction | ThinkAction | ReplyToUserAction
