import argparse
import json
from pathlib import Path
from .agent import EnterpriseAgent
from .retrieval import LocalRetriever

DEFAULT_DATA = Path(__file__).resolve().parents[2] / "data" / "records.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Enterprise Intelligence Agent")
    parser.add_argument("question", nargs="*", help="Question to ask")
    parser.add_argument("--simulate-transient", type=int, default=0,
                        help="Number of initial retrieval failures before success")
    parser.add_argument("--simulate-persistent", action="store_true",
                        help="Make every retrieval attempt fail")
    args = parser.parse_args()
    question = " ".join(args.question).strip()
    if not question:
        question = input("Ask the enterprise agent: ").strip()
    retriever = LocalRetriever(DEFAULT_DATA, failures_before_success=args.simulate_transient,
                               always_fail=args.simulate_persistent)
    result = EnterpriseAgent(DEFAULT_DATA, retriever).answer(question)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
