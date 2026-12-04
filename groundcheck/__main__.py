import argparse
import json
from io import BytesIO, TextIOWrapper
from pathlib import Path

from . import evaluate, load_reference
from .reference import read_local_input


def main() -> None:
    parser = argparse.ArgumentParser(description="Check an answer against a reference policy.")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--case", type=Path, help="JSON file with reference and answer strings")
    modes.add_argument("--reference", help="Policy document path or HTTP(S) URL")
    parser.add_argument("--answer", type=Path, help="UTF-8 answer file (requires --reference)")
    args = parser.parse_args()
    if bool(args.reference) != bool(args.answer):
        parser.error("--reference and --answer must be supplied together")
    try:
        if args.case:
            case = json.loads(read_local_input(args.case).decode("utf-8-sig"))
            if not isinstance(case, dict) or not {"reference", "answer"} <= case.keys():
                raise ValueError("Case must contain reference and answer fields.")
            reference, answer = case["reference"], case["answer"]
        else:
            reference = load_reference(args.reference)
            with TextIOWrapper(BytesIO(read_local_input(args.answer)), encoding="utf-8-sig") as stream:
                answer = stream.read()
        print(json.dumps(evaluate(reference, answer), indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
