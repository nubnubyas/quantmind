import argparse
from decimal import DecimalException
from .artifacts import run, verify, encode


def main():
    parser = argparse.ArgumentParser(description="Offline synthetic research")
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("run")
    generate.add_argument("--config", required=True)
    generate.add_argument("--out", required=True)
    commands.add_parser("verify").add_argument("directory")
    args = parser.parse_args()
    try:
        result = run(args.config, args.out) if args.command == "run" else verify(args.directory)
    except (OSError, ValueError, DecimalException, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    print(encode(result).decode().strip())


if __name__ == "__main__":
    main()
