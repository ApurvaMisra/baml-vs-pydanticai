client<llm> OpenAIClient {
  provider openai
  options {
    model "gpt-5.2"
    api_key env.OPENAI_API_KEY
    temperature 0.2
  }
}
