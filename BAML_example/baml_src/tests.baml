test ChooseSearchWebOnGeneralQuestion {
  functions [Chat]
  args {
    messages [
      {
        role "user"
        content "What are the latest announcements from Anthropic in April 2026?"
      }
    ]
    tool_results []
  }
}

test ProposesInternalDbForCompanyQuestion {
  functions [Chat]
  args {
    messages [
      {
        role "user"
        content "What did our last product launch retrospective conclude?"
      }
    ]
    tool_results []
  }
}

test RepliesWhenSufficientContext {
  functions [Chat]
  args {
    messages [
      {
        role "user"
        content "Summarize our Q1 product launch results."
      }
    ]
    tool_results [
      {
        tool_name "query_internal_db"
        input "product"
        output "doc-001: Q1 Product Launch Retrospective — The Q1 2026 launch exceeded activation targets by 18%. Onboarding drop-off remained highest at step 3 (payment)."
      }
    ]
  }
}
