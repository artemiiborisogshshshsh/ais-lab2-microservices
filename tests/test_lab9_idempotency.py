
"""Проверка идемпотентности потребителей Kafka."""

from copy import deepcopy

import pytest

from analytics_service import main as analytics
from order_read_service import main as read_model


def make_events(final_event):
    created = {
        "eventId": "idempotency-created",
        "orderId": "idempotency-order",
        "eventType": "OrderCreated",
        "version": 1,
        "timestamp": "2026-11-29T12:00:00+00:00",
        "payload": {
            "userId": "test-user",
            "items": [
                {
                    "productId": "test-product",
                    "quantity": 1,
                }
            ],
            "totalAmount": 1500.0,
        },
    }

    completed = {
        "eventId": "idempotency-completed",
        "orderId": "idempotency-order",
        "eventType": final_event,
        "version": 2,
        "timestamp": "2026-11-29T12:01:00+00:00",
        "payload": {},
    }

    return created, completed


@pytest.mark.parametrize(
    "final_event, expected_status",
    [
        ("OrderPaid", "PAID"),
        ("OrderCancelled", "CANCELLED"),
    ],
)
def test_analytics_duplicate_events(
    monkeypatch,
    final_event,
    expected_status,
):
    monkeypatch.setattr(analytics, "orders", {})
    monkeypatch.setattr(
        analytics,
        "processed_events",
        set(),
    )

    created, completed = make_events(final_event)

    analytics.apply_event(created)
    analytics.apply_event(completed)

    before = analytics.analytics_summary()

    # Имитируем повторную доставку событий.
    analytics.apply_event(created)
    analytics.apply_event(completed)
    analytics.apply_event(completed)

    after = analytics.analytics_summary()

    assert before == after
    assert after["totalOrders"] == 1
    assert after["processedEvents"] == 2

    assert (
        after["ordersByStatus"][expected_status]
        == 1
    )

    assert after["totalOrderAmount"] == 1500.0

    expected_paid = (
        1500.0 if expected_status == "PAID" else 0
    )

    assert after["paidOrderAmount"] == expected_paid


@pytest.mark.parametrize(
    "final_event, expected_status",
    [
        ("OrderPaid", "PAID"),
        ("OrderCancelled", "CANCELLED"),
    ],
)
def test_read_model_duplicate_events(
    monkeypatch,
    final_event,
    expected_status,
):
    monkeypatch.setattr(
        read_model,
        "orders_read",
        {},
    )

    monkeypatch.setattr(
        read_model,
        "processed_events",
        set(),
    )

    created, completed = make_events(final_event)

    read_model.apply_event(created)
    read_model.apply_event(completed)

    before = deepcopy(
        read_model.orders_read["idempotency-order"]
    )

    # Имитируем повторную доставку событий.
    read_model.apply_event(created)
    read_model.apply_event(completed)
    read_model.apply_event(completed)

    after = read_model.orders_read[
        "idempotency-order"
    ]

    assert before == after
    assert after["status"] == expected_status
    assert after["version"] == 2
    assert len(read_model.orders_read) == 1
    assert len(read_model.processed_events) == 2
