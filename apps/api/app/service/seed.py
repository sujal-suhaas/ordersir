import csv
import os
import secrets
from pathlib import Path
from uuid import UUID, uuid5

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.db import auth_sessions, menu_items, restaurant_tables, restaurants, settings, users
from app.identity.auth import hash_secret


def fixture_id(number: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-{number:012}")


RESTAURANT = fixture_id(1)
DEMO_ACCOUNTS = (
    (fixture_id(2), "waiter", "Demo waiter", "1616"),
    (uuid5(RESTAURANT, "kitchen"), "kitchen", "Demo kitchen", "4242"),
    (uuid5(RESTAURANT, "owner"), "owner", "Demo owner", "ordersir-demo-owner"),
)


def catalog(restaurant_id=RESTAURANT):
    with Path(__file__).with_name("demo_menu.tsv").open(encoding="utf-8", newline="") as stream:
        for i, entry in enumerate(csv.DictReader(stream, delimiter="\t")):
            names = {lang: entry[lang] for lang in ("en", "hi", "te", "ta", "kn")}
            yield {
                "id": fixture_id(10 + i)
                if restaurant_id == RESTAURANT and i < 3
                else uuid5(restaurant_id, names["en"]),
                "restaurant_id": restaurant_id,
                "names": names,
                "aliases": list(
                    dict.fromkeys([*names.values(), *entry["romanized_aliases"].split("|")])
                ),
                "category": entry["category"],
                "price_paise": int(entry["price_paise"]),
            }


def seed_catalog(conn, restaurant_id):
    conn.execute(insert(menu_items).on_conflict_do_nothing(), list(catalog(restaurant_id)))
    conn.execute(
        insert(restaurant_tables).on_conflict_do_nothing(),
        [
            {
                "id": fixture_id(3)
                if restaurant_id == RESTAURANT and label == 16
                else uuid5(restaurant_id, f"table-{label}"),
                "restaurant_id": restaurant_id,
                "label": str(label),
                "capacity": 4,
            }
            for label in range(13, 21)
        ],
    )


def bootstrap(engine, demo: bool, seed_data: bool):
    with engine.begin() as conn:
        # Concurrent starters share the same generated signing key and seed identity.
        conn.execute(
            insert(settings)
            .values(key="jwt_secret", value=secrets.token_urlsafe(48))
            .on_conflict_do_nothing()
        )
        signing_key = os.getenv("JWT_SECRET") or conn.scalar(
            select(settings.c.value).where(settings.c.key == "jwt_secret")
        )
        if not demo:
            conn.execute(
                delete(auth_sessions).where(
                    auth_sessions.c.user_id.in_(select(users.c.id).where(users.c.is_demo))
                )
            )
            return signing_key
        conn.execute(
            insert(restaurants)
            .values(id=RESTAURANT, name="OrderSir Demo Kitchen")
            .on_conflict_do_nothing()
        )
        for user_id, role, name, credential in DEMO_ACCOUNTS:
            if not conn.scalar(select(users.c.id).where(users.c.id == user_id)):
                conn.execute(
                    insert(users)
                    .values(
                        id=user_id,
                        restaurant_id=RESTAURANT,
                        identifier=role,
                        role=role,
                        name=name,
                        credential_hash=hash_secret(credential),
                        is_demo=True,
                    )
                    .on_conflict_do_nothing()
                )
        if seed_data:
            seed_catalog(conn, RESTAURANT)
        return signing_key
