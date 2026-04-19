import argparse
import asyncio

from dotenv import load_dotenv


def main():
    parser = argparse.ArgumentParser(description="PydanticAI deep-research agent.")
    parser.add_argument("question", nargs="+", help="Question to ask the agent.")
    parser.add_argument("--temporal", action="store_true", help="Run via Temporal workflow.")
    args = parser.parse_args()

    load_dotenv()
    question = " ".join(args.question)

    if args.temporal:
        from pydantic_example.temporal_workflow import run_via_temporal
        result = asyncio.run(run_via_temporal(question))
    else:
        from pydantic_example.agent import run_agent
        result = asyncio.run(run_agent(question))

    print("\n=== ANSWER ===")
    print(result.answer)
    print(f"\nConfidence: {result.confidence}")
    print(f"Citations: {len(result.citations)}")


if __name__ == "__main__":
    main()
