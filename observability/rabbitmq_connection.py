import os

import pika


def connect_rabbitmq():
    parameters = pika.URLParameters(
        os.environ["RABBITMQ_URL"]
    )

    parameters.connection_attempts = 15
    parameters.retry_delay = 2
    parameters.socket_timeout = 5
    parameters.stack_timeout = 10

    return pika.BlockingConnection(parameters)