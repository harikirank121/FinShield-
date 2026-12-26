"""Kafka producer/consumer adapter with retry handling and DLQ routing."""

import json
import time
from typing import Any, Callable, Dict, Optional

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

try:
    from confluent_kafka import Consumer, Producer, KafkaError  # type: ignore
    from confluent_kafka.admin import AdminClient, NewTopic  # type: ignore
    KAFKA_LIB_AVAILABLE = True
except Exception:
    KAFKA_LIB_AVAILABLE = False


def ensure_kafka_topics(bootstrap_servers: str, topics: list[str]) -> None:
    """Idempotently ensure Kafka topics exist prior to consuming."""
    if not KAFKA_LIB_AVAILABLE:
        return
    try:
        admin = AdminClient({"bootstrap.servers": bootstrap_servers})
        existing = set(admin.list_topics(timeout=5.0).topics.keys())
        missing = [NewTopic(t, num_partitions=1, replication_factor=1) for t in topics if t not in existing]
        if missing:
            futures = admin.create_topics(missing)
            for topic_name, fut in futures.items():
                try:
                    fut.result(timeout=5.0)
                    logger.info(f"Created Kafka topic '{topic_name}'")
                except Exception:
                    pass
    except Exception as exc:
        logger.warning(f"Kafka topic ensure skipped: {exc}")


class FinShieldKafkaProducer:
    """Publishes transaction events, alerts, and DLQ payloads to Apache Kafka."""

    def __init__(self, bootstrap_servers: Optional[str] = None, enabled: Optional[bool] = None):
        settings = get_settings()
        self.bootstrap_servers = bootstrap_servers or settings.KAFKA_BOOTSTRAP_SERVERS
        self.enabled = settings.KAFKA_ENABLED if enabled is None else enabled
        self._producer = None
        if self.enabled and KAFKA_LIB_AVAILABLE:
            try:
                self._producer = Producer(
                    {
                        "bootstrap.servers": self.bootstrap_servers,
                        "acks": "all",
                        "retries": 3,
                        "retry.backoff.ms": 200,
                    }
                )
            except Exception as exc:
                logger.warning(f"Kafka producer init failed, falling back to local mode: {exc}")
                self._producer = None

    def publish(self, topic: str, key: str, payload: Dict[str, Any], max_retries: int = 3) -> bool:
        """Publish JSON message with bounded exponential backoff retries."""
        if not self._producer:
            return False

        serialized = json.dumps(payload, default=str).encode("utf-8")
        for attempt in range(1, max_retries + 1):
            try:
                self._producer.produce(topic=topic, key=key.encode("utf-8"), value=serialized)
                self._producer.poll(0)
                return True
            except BufferError:
                self._producer.flush(1.0)
                time.sleep(0.1 * attempt)
            except Exception as exc:
                logger.error(f"Kafka publish attempt {attempt} failed: {exc}", extra={"transaction_id": key})
                time.sleep(0.2 * (2 ** (attempt - 1)))
        return False

    def flush(self, timeout: float = 5.0) -> None:
        if self._producer:
            self._producer.flush(timeout)


def run_kafka_consumer_loop(
    handler: Callable[[Dict[str, Any]], None],
    dlq_handler: Callable[[Dict[str, Any], str, str], None],
    poll_timeout: float = 1.0,
    max_messages: Optional[int] = None,
) -> int:
    """Consume raw transaction messages from Kafka, routing failures to DLQ."""
    settings = get_settings()
    if not KAFKA_LIB_AVAILABLE:
        raise RuntimeError("confluent-kafka library is not installed.")

    ensure_kafka_topics(
        settings.KAFKA_BOOTSTRAP_SERVERS,
        [settings.KAFKA_TOPIC_RAW, settings.KAFKA_TOPIC_DLQ, settings.KAFKA_TOPIC_ALERTS],
    )

    consumer = Consumer(
        {
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            "group.id": settings.KAFKA_CONSUMER_GROUP,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    dlq_producer = FinShieldKafkaProducer(enabled=True)
    consumer.subscribe([settings.KAFKA_TOPIC_RAW])

    processed_count = 0
    try:
        while max_messages is None or processed_count < max_messages:
            msg = consumer.poll(poll_timeout)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                logger.error(f"Kafka consumer error: {msg.error()}")
                continue

            raw_text = msg.value().decode("utf-8", errors="replace")
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError as exc:
                bad_payload = {"raw_text": raw_text}
                dlq_handler(bad_payload, "JSONDecodeError", str(exc))
                dlq_producer.publish(settings.KAFKA_TOPIC_DLQ, "invalid-json", bad_payload)
                consumer.commit(message=msg)
                continue

            success = False
            last_err = ""
            for attempt in range(1, 4):
                try:
                    handler(payload)
                    success = True
                    break
                except Exception as exc:
                    last_err = str(exc)
                    time.sleep(0.15 * (2 ** (attempt - 1)))

            if not success:
                tx_key = str(payload.get("transaction_id", "unknown"))
                dlq_handler(payload, "ProcessingError", last_err)
                dlq_producer.publish(settings.KAFKA_TOPIC_DLQ, tx_key, payload)

            consumer.commit(message=msg)
            processed_count += 1
    finally:
        dlq_producer.flush()
        consumer.close()

    return processed_count
