
"""Работа Order Service с PostgreSQL."""

import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import Order


def database_enabled() -> bool:
    return bool(os.getenv("ORDER_DB_HOST"))


def connect():
    return psycopg.connect(
        host=os.environ["ORDER_DB_HOST"],
        port=os.getenv("ORDER_DB_PORT", "5432"),
        dbname=os.environ["ORDER_DB_NAME"],
        user=os.environ["ORDER_DB_USER"],
        password=os.environ["ORDER_DB_PASSWORD"],
        connect_timeout=5,
        row_factory=dict_row,
    )


def initialize_database(seed_orders):
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                items JSONB NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN (
                        'PENDING',
                        'CONFIRMED',
                        'CANCELLED'
                    )
                ),
                total_amount DOUBLE PRECISION
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_orders_user_id
            ON orders (user_id)
        """)

        for order in seed_orders:
            insert_order(conn, order)


def insert_order(conn, order: Order):
    conn.execute(
        """
        INSERT INTO orders (
            id, user_id, created_at,
            items, status, total_amount
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING
        """,
        (
            order.id,
            order.user_id,
            order.created_at,
            Jsonb([
                item.model_dump()
                for item in order.items
            ]),
            order.status,
            order.total_amount,
        ),
    )


def save_order(order: Order):
    with connect() as conn:
        insert_order(conn, order)


def get_orders(user_id: str) -> list[Order]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM orders
            WHERE user_id = %s
            ORDER BY created_at, id
            """,
            (user_id,),
        ).fetchall()

    return [Order.model_validate(row) for row in rows]


def get_order(order_id: str) -> Order | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE id = %s",
            (order_id,),
        ).fetchone()

    return Order.model_validate(row) if row else None


def update_status(
    order_id: str,
    new_status: str,
) -> tuple[bool, bool]:

    with connect() as conn:
        row = conn.execute(
            """
            SELECT status FROM orders
            WHERE id = %s
            FOR UPDATE
            """,
            (order_id,),
        ).fetchone()

        if row is None:
            return False, False

        if row["status"] == new_status:
            return True, False

        if row["status"] != "PENDING":
            return False, False

        conn.execute(
            """
            UPDATE orders
            SET status = %s
            WHERE id = %s
            """,
            (new_status, order_id),
        )

    return True, True
