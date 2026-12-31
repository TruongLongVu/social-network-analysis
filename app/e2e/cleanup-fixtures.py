"""Delete only the unique test accounts and data created by a UI test run."""

import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as circle


def delete_accounts(usernames):
    if not usernames:
        print("No interrupted UI test accounts found.")
        return
    rows = circle.run(
        """MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
        WHERE account.username IN $usernames RETURN collect(person.id) AS ids""",
        usernames=usernames,
    )
    ids = rows[0]["ids"] if rows else []
    if ids:
        circle.run(
            """MATCH (notification:Notification)
            WHERE notification.actorId IN $ids OR notification.targetId IN $targets
            DETACH DELETE notification""",
            ids=ids,
            targets=[str(person_id) for person_id in ids],
        )
        circle.run(
            """MATCH (author:Person)-[:POSTED]->(post:Post)<-[:ON_POST]-(comment:Comment)
            WHERE author.id IN $ids DETACH DELETE comment""",
            ids=ids,
        )
        circle.run(
            """MATCH (person:Person)-[:POSTED]->(post:Post)
            WHERE person.id IN $ids DETACH DELETE post""",
            ids=ids,
        )
    circle.run(
        """MATCH (account:Account)
        WHERE account.username IN $usernames
        OPTIONAL MATCH (account)-[:HAS_PROFILE]->(person:Person)
        DETACH DELETE account, person""",
        usernames=usernames,
    )
    print(f"Cleaned up UI test accounts: {', '.join(usernames)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interrupted", action="store_true",
                        help="remove only test accounts named by this UI test")
    args = parser.parse_args()
    if args.interrupted:
        matches = circle.run(
            """MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
            WHERE account.username STARTS WITH 'ui'
              AND (person.displayName STARTS WITH 'Circle UI A '
                OR person.displayName STARTS WITH 'Circle UI B ')
            RETURN account.username AS username"""
        )
        delete_accounts([row["username"] for row in matches])
        return

    token = os.environ.get("CIRCLE_UI_TEST_TOKEN", "")
    if not token or not token.isalnum():
        raise SystemExit("Refusing cleanup: expected a unique alphanumeric test token.")

    delete_accounts([f"ui{token}a", f"ui{token}b"])


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"UI test fixture cleanup failed: {error}", file=sys.stderr)
        raise
