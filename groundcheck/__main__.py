import argparse
import json
from pathlib import Path

from . import evaluate


def main() -> None:
    parser = argparse.ArgumentParser(description="Check an answer against a reference policy.")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--case", type=Path, help="JSON file with reference and answer strings")
    modes.add_argument("--reference", type=Path, help="UTF-8 policy file")
    parser.add_argument("--answer", type=Path, help="UTF-8 answer file (requires --reference)")
    args = parser.parse_args()
    if bool(args.reference) != bool(args.answer):
        parser.error("--reference and --answer must be supplied together")
    try:
        if args.case:
            case = json.loads(args.case.read_text(encoding="utf-8-sig"))
            if not isinstance(case, dict) or not {"reference", "answer"} <= case.keys():
                raise ValueError("Case must contain reference and answer fields.")
            reference, answer = case["reference"], case["answer"]
        else:
            reference = args.reference.read_text(encoding="utf-8-sig")
            answer = args.answer.read_text(encoding="utf-8-sig")
        print(json.dumps(evaluate(reference, answer), indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
