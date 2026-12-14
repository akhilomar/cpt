import argparse
import logging
import sys

from .config import ConfigError


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m watcher")
    sub = parser.add_subparsers(dest="cmd", required=True)
    tm = sub.add_parser("test-match", help="show the decision for one title")
    tm.add_argument("title")
    tm.add_argument("--description", help="file with a job description")
    tm.add_argument("--location", help="location text to check")
    cc = sub.add_parser("check-company", help="detect a company's hiring system and try it")
    cc.add_argument("target", help="company name from companies.yaml, or a URL")
    cc.add_argument("--dump", nargs="?", const="dumps", help="save raw responses (default dumps/)")
    run = sub.add_parser("run", help="fetch, match, push, save state")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--company")
    sub.add_parser("notify-test", help="send one test push to NTFY_TOPIC")
    sub.add_parser("trends", help="write reports/trends.md from state/seen.json")
    mail = sub.add_parser("mail", help="push matching jobs from Gmail job-alert emails")
    mail.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles cannot print every job title
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)

    try:
        if args.cmd == "test-match":
            from .config import load_roles
            from .match import location_ok, match
            roles = load_roles()
            desc = open(args.description, encoding="utf-8").read() if args.description else None
            d = match(args.title, lambda: desc, roles)
            print(f"normalized: {d.normalized}\ndecision: {d.result}\nrule: {d.rule}\nscore: {d.score}")
            if args.location is not None:
                print(f"location ok: {location_ok(args.location, roles)}")
            return 0
        if args.cmd == "check-company":
            from .discover import check
            return check(args.target, dump_dir=args.dump)
        if args.cmd == "run":
            from .runner import run as do_run
            summary = do_run(dry_run=args.dry_run, only=args.company)
            return 0
        if args.cmd == "trends":
            from .trends import write
            write()
            return 0
        if args.cmd == "mail":
            from .mail import run as mail_run
            return mail_run(dry_run=args.dry_run)
        if args.cmd == "notify-test":
            from .notify import notify_test
            return 0 if notify_test() else 1
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
