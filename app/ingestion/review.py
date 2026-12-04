"""The human review queue for conflict candidates.

Usage:
    python -m app.ingestion.review list
    python -m app.ingestion.review approve 3 --by vijendra
    python -m app.ingestion.review reject 4 --by vijendra --note "different topic"
    python -m app.ingestion.review approve-all --by vijendra     # only after reading the list!
"""

import argparse
import sys
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance import service
from app.governance.models import Record, ReviewItem


class ReviewError(Exception):
    pass


def list_items(session: Session, status: str | None = "pending") -> list[ReviewItem]:
    query = select(ReviewItem).order_by(ReviewItem.review_id)
    if status:
        query = query.where(ReviewItem.status == status)
    return list(session.execute(query).scalars())


def describe(session: Session, item: ReviewItem) -> dict:
    older = session.get(Record, item.older_record_id)
    newer = session.get(Record, item.newer_record_id)
    return {
        "review_id": item.review_id,
        "status": item.status,
        "signal": item.signal,
        "similarity": item.similarity,
        "reason": item.reason,
        "older": {"ref": older.ref, "title": older.title, "status": older.lifecycle_status,
                  "effective_date": older.content.get("effective_date"), "body": older.content.get("body")},
        "newer": {"ref": newer.ref, "title": newer.title, "status": newer.lifecycle_status,
                  "effective_date": newer.content.get("effective_date"), "body": newer.content.get("body")},
        "decided_by": item.decided_by,
        "decision_note": item.decision_note,
    }


def _pending(session: Session, review_id: int) -> ReviewItem:
    item = session.get(ReviewItem, review_id)
    if item is None:
        raise ReviewError(f"Review item {review_id} not found")
    if item.status != "pending":
        raise ReviewError(f"Review item {review_id} is already {item.status}")
    return item


def approve(session: Session, review_id: int, approved_by: str, note: str | None = None) -> ReviewItem:
    item = _pending(session, review_id)
    older = session.get(Record, item.older_record_id)
    newer = session.get(Record, item.newer_record_id)
    service.link_supersession(
        session, item.older_record_id, item.newer_record_id, actor=approved_by, approved_by=approved_by,
        reason=f"Review #{review_id}: {newer.ref} replaces {older.ref}. {note or item.reason or ''}".strip(),
    )
    now = datetime.now(timezone.utc)
    item.status, item.decided_by, item.decided_at, item.decision_note = "approved", approved_by, now, note
    # Other pending items about the same older record are now settled.
    for other in session.execute(select(ReviewItem).where(
            ReviewItem.status == "pending", ReviewItem.older_record_id == item.older_record_id,
            ReviewItem.review_id != review_id)).scalars():
        other.status, other.decided_by, other.decided_at = "resolved", approved_by, now
        other.decision_note = f"Settled by review #{review_id}"
    session.commit()
    return item


def reject(session: Session, review_id: int, rejected_by: str, note: str | None = None) -> ReviewItem:
    item = _pending(session, review_id)
    item.status, item.decided_by = "rejected", rejected_by
    item.decided_at, item.decision_note = datetime.now(timezone.utc), note
    session.commit()
    return item


def _print(session: Session, item: ReviewItem) -> None:
    d = describe(session, item)
    print(f"\n#{d['review_id']} [{d['status']}] signal={d['signal']} similarity={d['similarity']}")
    print(f"  OLDER {d['older']['ref']} ({d['older']['effective_date']}) {d['older']['title']}")
    print(f"        {d['older']['body'][:160].replace(chr(10), ' ')}")
    print(f"  NEWER {d['newer']['ref']} ({d['newer']['effective_date']}) {d['newer']['title']}")
    print(f"        {d['newer']['body'][:160].replace(chr(10), ' ')}")
    print(f"  Why:  {d['reason']}")


def main(argv=None) -> None:
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description="Review conflict candidates.")
    sub = parser.add_subparsers(dest="command", required=True)
    p_list = sub.add_parser("list")
    p_list.add_argument("--all", action="store_true", help="Show decided items too")
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("review_id", type=int)
        p.add_argument("--by", required=True, help="Your name (recorded as the approver)")
        p.add_argument("--note", default=None)
    p_all = sub.add_parser("approve-all")
    p_all.add_argument("--by", required=True)
    args = parser.parse_args(argv)

    with SessionLocal() as session:
        try:
            if args.command == "list":
                items = list_items(session, None if args.all else "pending")
                for item in items:
                    _print(session, item)
                print(f"\n{len(items)} item(s).")
            elif args.command == "approve":
                approve(session, args.review_id, args.by, args.note)
                print(f"Approved #{args.review_id}: older section is now superseded.")
            elif args.command == "reject":
                reject(session, args.review_id, args.by, args.note)
                print(f"Rejected #{args.review_id}: both sections stay active.")
            elif args.command == "approve-all":
                count = 0
                for item in list_items(session, "pending"):
                    session.refresh(item)
                    if item.status == "pending":
                        approve(session, item.review_id, args.by, "approved in bulk")
                        count += 1
                print(f"Approved {count} item(s).")
        except (ReviewError, service.GovernanceError) as exc:
            sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
