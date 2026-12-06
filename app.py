import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from random import choice
from threading import Thread
from time import sleep
from uuid import uuid4

from flask import Flask, send_from_directory
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError

app = Flask(__name__)

# Se usar outro Kafka, coloque aqui o endereço do broker (host:porta).
KAFKA_ADDRESS = "kafka:9092"
TOPIC = "access-logs"
DATABASE = "/data/access-logs.sqlite3"
producer = None


@app.get("/")
def index():
    return send_from_directory(app.root_path, "index.html")


@app.post("/logs")
def generate_log():
    global producer

    path, status = choice([
        ("/", 200),
        ("/produtos", 200),
        ("/conta", 403),
        ("/pagina-antiga", 404),
    ])
    log = {
        "id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "method": "GET",
        "path": path,
        "status": status,
    }

    try:
        if producer is None:
            producer = KafkaProducer(
                bootstrap_servers=KAFKA_ADDRESS,
                api_version_auto_timeout_ms=3000,
                max_block_ms=5000,
                request_timeout_ms=5000,
                acks="all",
            )
        record = producer.send(TOPIC, json.dumps(log).encode("utf-8")).get(timeout=8)
    except KafkaError:
        app.logger.exception("Falha ao publicar log")
        return {"error": "O Kafka não confirmou o envio. Tente novamente."}, 503

    return {"log": log, "topic": record.topic, "offset": record.offset}, 201


def archive_logs():
    with closing(sqlite3.connect(DATABASE)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS access_logs (payload TEXT NOT NULL UNIQUE)")

        while True:
            try:
                with closing(KafkaConsumer(
                    TOPIC,
                    bootstrap_servers=KAFKA_ADDRESS,
                    group_id="access-log-reader-archive",
                    auto_offset_reset="earliest",
                    enable_auto_commit=False,
                    api_version_auto_timeout_ms=3000,
                )) as consumer:
                    for record in consumer:
                        with db:
                            db.execute(
                                "INSERT INTO access_logs (payload) VALUES (?) "
                                "ON CONFLICT(payload) DO NOTHING",
                                (record.value.decode("utf-8"),),
                            )
                        consumer.commit()
            except (KafkaError, sqlite3.Error):
                app.logger.exception("Falha ao arquivar logs. Tentando novamente.")
                sleep(2)


if __name__ == "__main__":
    Thread(target=archive_logs, daemon=True).start()
    app.run(host="0.0.0.0", port=8080, threaded=False)
