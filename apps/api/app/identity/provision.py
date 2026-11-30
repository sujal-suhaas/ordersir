"""Create restaurants and staff from a trusted operator shell connected to the database."""

import argparse
import re
import sys
from getpass import getpass
from uuid import UUID, uuid4

from sqlalchemy import create_engine, insert, select
from sqlalchemy.exc import IntegrityError

from app.db import database_url, restaurants, users
from app.identity.auth import hash_secret
from app.service.seed import seed_catalog


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    restaurant = commands.add_parser("restaurant", help="Create a restaurant and print its ID")
    restaurant.add_argument("name")
    restaurant.add_argument("--starter-catalog", action="store_true")
    staff = commands.add_parser("staff", help="Create a non-demo staff account")
    staff.add_argument("restaurant_id", type=UUID)
    staff.add_argument("identifier")
    staff.add_argument("role", choices=("owner", "manager", "waiter", "kitchen"))
    staff.add_argument("name")
    args = parser.parse_args(argv)
    if not args.name.strip():
        parser.error("Name is required.")

    if args.command == "staff":
        identifier = args.identifier.strip().casefold()
        if not 1 <= len(identifier) <= 256:
            parser.error("Staff ID must have 1 to 256 characters.")
        if argv is None and not sys.stdin.isatty():
            parser.error("Open an interactive terminal to enter the staff credential securely.")
        pin = args.role in {"waiter", "kitchen"}
        credential = getpass("Staff PIN: " if pin else "Staff password: ")
        if pin:
            if not re.fullmatch(r"[0-9]{8,12}", credential):
                parser.error("Waiter and kitchen PINs must have 8 to 12 digits.")
        elif not 16 <= len(credential) <= 256:
            parser.error("Owner and manager passwords must have 16 to 256 characters.")
        if credential != getpass("Confirm credential: "):
            parser.error("The credentials do not match.")

    engine = create_engine(database_url(), hide_parameters=True)
    try:
        with engine.begin() as conn:
            if args.command == "restaurant":
                restaurant_id = uuid4()
                conn.execute(insert(restaurants).values(id=restaurant_id, name=args.name.strip()))
                if args.starter_catalog:
                    seed_catalog(conn, restaurant_id)
            else:
                restaurant_id = args.restaurant_id
                if (
                    conn.scalar(select(restaurants.c.id).where(restaurants.c.id == restaurant_id))
                    is None
                ):
                    parser.error("That restaurant ID does not exist.")
                conn.execute(
                    insert(users).values(
                        id=uuid4(),
                        restaurant_id=restaurant_id,
                        identifier=identifier,
                        name=args.name.strip(),
                        role=args.role,
                        credential_hash=hash_secret(credential),
                        is_demo=False,
                    )
                )
    except IntegrityError:
        parser.error("Unable to create the account. Staff IDs must be unique.")
    finally:
        engine.dispose()

    if args.command == "restaurant":
        print(restaurant_id)
    else:
        print(f"Created {args.role} account {identifier}.")


if __name__ == "__main__":
    main()
