
"""Сквозное тестирование системы для ЛР9."""

import json
import os
import subprocess
import time
from uuid import uuid4

import httpx
import pytest

from test_jaeger_integration import wait_for_order_logs
from observability.tracing import create_tracer_provider
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)
from test_jaeger_integration import get_trace

GATEWAY_URL = "http://localhost:8090"
ANALYTICS_URL = "http://localhost:8006"


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LAB9_E2E") != "1",
    reason="Requires running Docker Compose",
)


@pytest.fixture
def authenticated_client():

    username = f"e2e_{uuid4().hex[:12]}"
    email = f"{username}@example.com"
    password = "E2EDemo123!"

    provider = create_tracer_provider(
        "lab9-e2e",
        endpoint="http://127.0.0.1:4318/v1/traces",
    )

    tracer = provider.get_tracer(__name__)

    try:
        with tracer.start_as_current_span(
            "Complete E2E order flow"
        ) as span:

            trace_id = format(
                span.get_span_context().trace_id,
                "032x",
            )

            headers = {}

            TraceContextTextMapPropagator().inject(
                headers
            )

            print(f"\nTrace ID: {trace_id}")

            with httpx.Client(
                base_url=GATEWAY_URL,
                timeout=15,
                headers=headers,
            ) as client:

                response = client.post(
                    "/auth/register",
                    json={
                        "username": username,
                        "email": email,
                        "phone": "+79990000000",
                        "password": password,
                    },
                )

                assert response.status_code == 201, response.text

                print("[OK] Registration: HTTP 201")

                response = client.post(
                    "/auth/login",
                    json={
                        "email": email,
                        "password": password,
                    },
                )

                assert response.status_code == 200, response.text

                token = response.json()["access_token"]
                assert token

                client.headers["Authorization"] = (
                    f"Bearer {token}"
                )

                print("[OK] Authentication: JWT received")

                response = client.get("/auth/me")
                assert response.status_code == 200

                user_id = response.json()["user_id"]

                yield client, user_id, trace_id

    finally:
        provider.force_flush(timeout_millis=10000)
        provider.shutdown()


def get_analytics():

    response = httpx.get(
        f"{ANALYTICS_URL}/analytics/summary",
        timeout=10,
    )

    response.raise_for_status()

    return response.json()


def wait_until(check, description, timeout=60):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        result = check()

        if result is not None:
            return result

        time.sleep(1)

    pytest.fail(f"Timeout: {description}")


def inspect_order(order_id):
    """Проверить PostgreSQL, Outbox и CQRS."""

    script = """
import json
import sys
import urllib.request
from urllib.error import HTTPError

from order_service.database import connect

order_id = sys.argv[1]

with connect() as conn:

    order = conn.execute(
        '''
        SELECT status, total_amount
        FROM orders
        WHERE id = %s
        ''',
        (order_id,),
    ).fetchone()

    outbox = conn.execute(
        '''
        SELECT COUNT(*) AS total,
               COUNT(published_at) AS published
        FROM outbox_events
        WHERE order_id = %s
        ''',
        (order_id,),
    ).fetchone()

try:
    with urllib.request.urlopen(
        f"http://order-read-service:8000/orders/{order_id}",
        timeout=5,
    ) as response:
        projection = json.load(response)

except HTTPError as error:
    if error.code != 404:
        raise
    projection = None

print(json.dumps({
    "order": order,
    "outbox": outbox,
    "projection": projection,
}))
"""

    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T",
            "order-service", "python",
            "-c", script, order_id,
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )

    return json.loads(result.stdout)


@pytest.mark.parametrize(
    "simulate_failure, expected_status, read_status",
    [
        (False, "CONFIRMED", "PAID"),
        (True, "CANCELLED", "CANCELLED"),
    ],
)
def test_complete_order_flow(
    authenticated_client,
    simulate_failure,
    expected_status,
    read_status,
):

    client, user_id, trace_id = authenticated_client
    
    print(f"\n--- E2E: {expected_status} ---")

    before = get_analytics()

    # 1. Получаем реальный товар из каталога.

    response = client.get("/catalog/products")

    assert response.status_code == 200, response.text

    products = response.json()["products"]
    catalog_instance = response.json()["instance_id"]
    assert products

    product = products[0]
    amount = float(product["price"])

    print(
        f"[OK] Catalog: {product['name']}, "
        f"price={amount}"
    )

    # 2. Создаём заказ.

    start_time = time.time_ns() - 1_000_000_000

    response = client.post(
        "/orders",
        json={
            "userId": user_id,
            "items": [
                {
                    "productId": product["id"],
                    "quantity": 1,
                }
            ],
            "totalAmount": amount,
            "simulateFailure": simulate_failure,
        },
    )

    assert response.status_code == 201, response.text

    order_id = response.json()["id"]

    print(f"[OK] Order created: {order_id}")

    # 3. Ожидаем завершения Saga.

    def check_status():

        response = client.get(
            f"/orders/{order_id}"
        )

        assert response.status_code == 200, response.text

        order = response.json()

        if order["status"] == expected_status:
            return order

        return None

    order = wait_until(
        check_status,
        "Order final status",
        timeout=30,
    )

    assert order["userId"] == user_id

    print(f"[OK] Saga: {order['status']}")

    # 4. Проверяем БД, Outbox и CQRS.

    def check_projection():

        result = inspect_order(order_id)
        projection = result["projection"]

        if (
            projection is not None
            and projection["status"] == read_status
            and result["outbox"]["published"] == 2
        ):
            return result

        return None

    result = wait_until(
        check_projection,
        "Kafka and CQRS",
    )

    assert result["order"]["status"] == expected_status

    assert result["order"]["total_amount"] == pytest.approx(
        amount
    )

    assert result["outbox"]["total"] == 2
    assert result["outbox"]["published"] == 2

    assert result["projection"]["version"] == 2
    assert result["projection"]["id"] == order_id

    print("[OK] PostgreSQL: order saved")
    print("[OK] Kafka Outbox: 2/2 published")
    print(f"[OK] CQRS: {read_status}, version=2")

    # 5. Проверяем уведомление.

    notification_message = (
        "Cancellation notification sent"
        if simulate_failure
        else "Payment notification sent"
    )

    wait_for_order_logs(
        order_id,
        start_time,
        {
            (
                "notification-service",
                notification_message,
            ),
        },
    )

    print(f"[OK] Notification: {notification_message}")

    # 6. Проверяем обновление аналитики.

    def check_analytics():

        current = get_analytics()

        if (
            current["totalOrders"]
            >= before["totalOrders"] + 1
            and current["processedEvents"]
            >= before["processedEvents"] + 2
        ):
            return current

        return None

    after = wait_until(
        check_analytics,
        "Analytics update",
    )

    assert after["totalOrders"] == (
        before["totalOrders"] + 1
    )

    assert after["processedEvents"] == (
        before["processedEvents"] + 2
    )

    for status in ("CREATED", "PAID", "CANCELLED"):

        expected_increment = (
            1 if status == read_status else 0
        )

        assert after["ordersByStatus"][status] == (
            before["ordersByStatus"][status]
            + expected_increment
        )

    assert after["totalOrderAmount"] == pytest.approx(
        before["totalOrderAmount"] + amount
    )

    expected_paid_amount = (
        0 if simulate_failure else amount
    )

    assert after["paidOrderAmount"] == pytest.approx(
        before["paidOrderAmount"]
        + expected_paid_amount
    )

    print("[OK] Analytics: orders +1, events +2")
    print(f"[OK] Analytics: {read_status} +1")

    expected_services = {
        "api-gateway",
        "auth-service",
        catalog_instance,
        "order-service",
        "payment-service",
        "notification-service",
        "order-read-service",
        "analytics-service",
    }

    final_event = (
        "OrderCancelled"
        if simulate_failure
        else "OrderPaid"
    )

    expected_events = {
        "OrderCreated",
        final_event,
    }

    def check_trace():

        spans = get_trace(trace_id)

        services = {
            span["service"]
            for span in spans
        }

        if not expected_services.issubset(services):
            return None

        for service, span_name in (
            (
                "order-service",
                "publish kafka orders-events",
            ),
            (
                "order-read-service",
                "consume kafka orders-events",
            ),
            (
                "analytics-service",
                "consume kafka orders-events",
            ),
        ):

            observed_events = {
                span["attributes"].get("event.type")
                for span in spans
                if span["service"] == service
                and span["name"] == span_name
                and span["attributes"].get("order.id")
                == order_id
            }

            if not expected_events.issubset(
                observed_events
            ):
                return None

        return spans

    spans = wait_until(
        check_trace,
        "Complete distributed trace",
        timeout=60,
    )

    assert all(
        span["trace_id"] == trace_id
        for span in spans
    )

    print("[OK] Jaeger: all required services traced")
    print(f"[OK] Jaeger: {len(spans)} spans")

    print(
        f"Trace URL: "
        f"http://localhost:16686/trace/{trace_id}"
    )

    print(f"E2E {expected_status}: SUCCESS")
