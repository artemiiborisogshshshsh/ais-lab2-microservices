
import os
import unittest

from unittest.mock import patch

import pika

from observability.rabbitmq_connection import connect_rabbitmq


TEST_URL = "amqp://test:test@rabbitmq:5672/%2F"


class TestRabbitMQConnection(unittest.TestCase):

    @patch.dict(os.environ, {"RABBITMQ_URL": TEST_URL})
    @patch("observability.rabbitmq_connection.pika.BlockingConnection")
    def test_connection_created(self, mock_connection):
        result = connect_rabbitmq()

        mock_connection.assert_called_once()

        self.assertIs(
            result,
            mock_connection.return_value,
        )

    @patch.dict(os.environ, {"RABBITMQ_URL": TEST_URL})
    @patch("observability.rabbitmq_connection.pika.BlockingConnection")
    def test_connection_attempts(self, mock_connection):
        connect_rabbitmq()

        parameters = mock_connection.call_args.args[0]

        self.assertEqual(
            parameters.connection_attempts,
            15,
        )

    @patch.dict(os.environ, {"RABBITMQ_URL": TEST_URL})
    @patch("observability.rabbitmq_connection.pika.BlockingConnection")
    def test_retry_delay(self, mock_connection):
        connect_rabbitmq()

        parameters = mock_connection.call_args.args[0]

        self.assertEqual(parameters.retry_delay, 2)

    @patch.dict(os.environ, {"RABBITMQ_URL": TEST_URL})
    @patch("observability.rabbitmq_connection.pika.BlockingConnection")
    def test_connection_timeouts(self, mock_connection):
        connect_rabbitmq()

        parameters = mock_connection.call_args.args[0]

        self.assertEqual(parameters.socket_timeout, 5)
        self.assertEqual(parameters.stack_timeout, 10)

    @patch.dict(os.environ, {}, clear=True)
    @patch("observability.rabbitmq_connection.pika.BlockingConnection")
    def test_missing_environment_variable(self, mock_connection):
        with self.assertRaises(KeyError):
            connect_rabbitmq()

        mock_connection.assert_not_called()

    @patch.dict(os.environ, {"RABBITMQ_URL": TEST_URL})
    @patch("observability.rabbitmq_connection.pika.BlockingConnection")
    def test_connection_error(self, mock_connection):
        mock_connection.side_effect = (
            pika.exceptions.AMQPConnectionError()
        )

        with self.assertRaises(
            pika.exceptions.AMQPConnectionError
        ):
            connect_rabbitmq()


if __name__ == "__main__":
    unittest.main(verbosity=2)
