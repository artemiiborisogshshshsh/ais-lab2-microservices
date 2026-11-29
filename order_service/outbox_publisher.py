
"""Публикация событий Transactional Outbox в Kafka."""

import json
import os

from threading import Event

from confluent_kafka import Producer

from opentelemetry.context import Context
from opentelemetry.trace import SpanKind
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)

from .database import connect
from observability.logging import get_service_logger


logger = get_service_logger(
    "order-service",
    __name__,
)

TOPIC = "orders-events"

propagator = TraceContextTextMapPropagator()


def create_producer():
    return Producer({
        "bootstrap.servers": os.environ[
            "KAFKA_BOOTSTRAP_SERVERS"
        ],
        "acks": "all",
        "enable.idempotence": True,
        "message.timeout.ms": 8000,
    })


def publish_next(producer, tracer) -> bool:
    """Отправить очередное неопубликованное событие."""

    with connect() as conn:

        row = conn.execute("""
            SELECT sequence_id, event, trace_headers
            FROM outbox_events
            WHERE published_at IS NULL
            ORDER BY sequence_id
            LIMIT 1
            FOR UPDATE
        """).fetchone()

        if row is None:
            return False

        event = row["event"]

        parent_context = propagator.extract(
            carrier=row["trace_headers"],
            context=Context(),
        )

        with tracer.start_as_current_span(
            "publish kafka orders-events",
            context=parent_context,
            kind=SpanKind.PRODUCER,
        ) as span:

            span.set_attribute(
                "messaging.system",
                "kafka",
            )

            span.set_attribute(
                "messaging.destination.name",
                TOPIC,
            )

            span.set_attribute(
                "order.id",
                event["orderId"],
            )

            span.set_attribute(
                "event.type",
                event["eventType"],
            )

            headers = {}
            propagator.inject(headers)

            result = {
                "delivered": False,
                "error": None,
            }

            def on_delivery(error, message):
                if error is not None:
                    result["error"] = str(error)
                else:
                    result["delivered"] = True

            producer.produce(
                topic=TOPIC,
                key=event["orderId"].encode("utf-8"),
                value=json.dumps(
                    event,
                    ensure_ascii=False,
                ).encode("utf-8"),
                headers=headers,
                on_delivery=on_delivery,
            )

            remaining = producer.flush(10)

            if remaining or not result["delivered"]:
                raise RuntimeError(
                    "Kafka delivery failed: "
                    f"{result['error']}"
                )

            conn.execute(
                """
                UPDATE outbox_events
                SET published_at = NOW()
                WHERE sequence_id = %s
                """,
                (row["sequence_id"],),
            )

            conn.commit()

            logger.info(
                "Outbox event published to Kafka",
                extra={
                    "order_id": event["orderId"],
                    "event": event["eventType"],
                },
            )

    return True


def run_outbox_publisher(stop_event: Event, tracer):
    """Публиковать события до остановки сервиса."""

    producer = None

    logger.info("Outbox Publisher started")

    while not stop_event.is_set():

        try:
            if producer is None:
                producer = create_producer()

            published = publish_next(
                producer,
                tracer,
            )

            if not published:
                stop_event.wait(0.5)

        except Exception as error:
            logger.error(
                "Outbox publication failed: %s",
                error,
            )

            producer = None

            stop_event.wait(3)

    logger.info("Outbox Publisher stopped")
