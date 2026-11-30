
"""Распределённая трассировка потребителей Kafka."""

from opentelemetry.context import Context
from opentelemetry.trace import SpanKind
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)


propagator = TraceContextTextMapPropagator()


def extract_kafka_context(message):
    """Восстановить контекст из Kafka headers."""

    headers = {}

    for key, value in message.headers or []:

        if key not in ("traceparent", "tracestate"):
            continue

        if isinstance(value, bytes):
            try:
                value = value.decode("ascii")
            except UnicodeDecodeError:
                continue

        if isinstance(value, str):
            headers[key] = value

    return propagator.extract(
        headers,
        context=Context(),
    )


def process_kafka_message(message, tracer, handler):
    """Обработать событие с сохранением Trace ID."""

    if tracer is None:
        return handler(message.value)

    event = message.value

    parent_context = extract_kafka_context(message)

    with tracer.start_as_current_span(
        "consume kafka orders-events",
        context=parent_context,
        kind=SpanKind.CONSUMER,
        attributes={
            "messaging.system": "kafka",
            "messaging.destination.name": message.topic,
            "messaging.operation.name": "process",
            "messaging.kafka.offset": message.offset,
            "order.id": event["orderId"],
            "event.type": event["eventType"],
            "event.version": event["version"],
        },
    ):
        return handler(event)
