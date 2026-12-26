"""Standalone Kafka Stream Consumer worker entrypoint for real-time scoring."""

from typing import Any, Dict

from backend.app.core.config import get_settings
from backend.app.core.database import SessionLocal
from backend.app.core.logging import configure_logging, get_logger
from backend.app.models.entities import DeadLetterEvent, PipelineRun
from pipelines.batch_etl import process_single_transaction
from pipelines.kafka_client import FinShieldKafkaProducer, run_kafka_consumer_loop

logger = get_logger(__name__)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    logger.info("Starting FinShield Kafka stream worker", extra={"event_type": "worker_start"})

    db = SessionLocal()
    run = PipelineRun(
        pipeline_name="kafka_realtime_consumer",
        pipeline_type="kafka_stream",
        status="running",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    producer = FinShieldKafkaProducer(enabled=True)

    def handle_message(payload: Dict[str, Any]) -> None:
        res = process_single_transaction(
            db=db,
            raw_payload=payload,
            pipeline_run_id=run.id,
            kafka_producer=producer,
        )
        run.records_read += 1
        if res["status"] == "processed":
            run.records_processed += 1
        elif res["status"] == "duplicate":
            run.records_deduplicated += 1
        elif res["status"] == "dlq":
            run.records_dlq += 1
        db.commit()

    def handle_dlq(payload: Dict[str, Any], err_type: str, err_msg: str) -> None:
        dlq = DeadLetterEvent(
            source_topic=settings.KAFKA_TOPIC_RAW,
            raw_payload=payload,
            error_type=err_type,
            error_message=err_msg,
            pipeline_run_id=run.id,
        )
        db.add(dlq)
        run.records_read += 1
        run.records_dlq += 1
        db.commit()

    try:
        run_kafka_consumer_loop(handler=handle_message, dlq_handler=handle_dlq)
    finally:
        producer.flush()
        db.close()


if __name__ == "__main__":
    main()
