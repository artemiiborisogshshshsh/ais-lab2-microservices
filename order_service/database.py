
"""Работа Order Service с PostgreSQL."""

import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import Order

from datetime import datetime, timezone
from uuid import uuid5, NAMESPACE_URL

from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)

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

        conn.execute("""
            CREATE TABLE IF NOT EXISTS outbox_events (
                sequence_id BIGSERIAL PRIMARY KEY,
                event_id TEXT NOT NULL UNIQUE,
                order_id TEXT NOT NULL REFERENCES orders(id),
                version INTEGER NOT NULL,
                event JSONB NOT NULL,
                trace_headers JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                published_at TIMESTAMPTZ,
                UNIQUE (order_id, version)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_outbox_pending
            ON outbox_events (sequence_id)
            WHERE published_at IS NULL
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

        enqueue_event(
            conn=conn,
            order_id=order.id,
            event_type="OrderCreated",
            version=1,
            payload={
                "userId": order.user_id,
                "items": [
                    item.model_dump(by_alias=True)
                    for item in order.items
                ],
                "totalAmount": order.total_amount,
            },
        )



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

        event_types = {
            "CONFIRMED": "OrderPaid",
            "CANCELLED": "OrderCancelled",
        }

        created_event = conn.execute(
            """
            SELECT event_id
            FROM outbox_events
            WHERE order_id = %s AND version = 1
            """,
            (order_id,),
        ).fetchone()

        if created_event is not None:
            enqueue_event(
                conn=conn,
                order_id=order_id,
                event_type=event_types[new_status],
                version=2,
                payload={},
            )

    return True, True


def enqueue_event(
    conn,
    order_id: str,
    event_type: str,
    version: int,
    payload: dict,
):
    """Сохранить событие для последующей отправки в Kafka."""

    event_id = str(
        uuid5(
            NAMESPACE_URL,
            f"ais:orders:{order_id}:{version}",
        )
    )

    event = {
        "eventId": event_id,
        "orderId": order_id,
        "eventType": event_type,
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }

    trace_headers = {}

    TraceContextTextMapPropagator().inject(
        trace_headers
    )

    conn.execute(
        """
        INSERT INTO outbox_events (
            event_id,
            order_id,
            version,
            event,
            trace_headers
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (order_id, version) DO NOTHING
        """,
        (
            event_id,
            order_id,
            version,
            Jsonb(event),
            Jsonb(trace_headers),
        ),
    )
