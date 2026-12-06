# Kafka Access Log Reader

![Display messages](./apache-web-server/assets/imgs/display_messages.png)

A complete Kafka publishing demo with two Docker Compose services. A Python web server serves the page and publishes events. The web service also reads the topic and archives each event in SQLite. The broker runs the official `apache/kafka` image in KRaft mode.

## Generate a log

With Docker and Docker Compose installed, run this from the project directory:

```sh
docker compose up --build
```

Open the site and click **Gerar log** (Generate log). Each click creates a simulated access log with an ID, UTC timestamp, HTTP method, path, and status code. The server publishes the JSON to `access-logs`, which Kafka creates on the first publish. The page displays the event and its offset after Kafka acknowledges it. [Open the local site](http://localhost:8080)

## Read events from Kafka

While Compose is running, open another terminal in the project directory and run:

```sh
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server kafka:9092 --topic access-logs --from-beginning
```

Press `Ctrl+C` to exit the consumer and run `docker compose down` to stop the services.

## Read archived logs from SQLite

The web service saves events to `/data/access-logs.sqlite3` in the `log-data` Docker volume. The archive is updated in the background after publication and survives `docker compose down`.

```sh
docker compose exec web python -c 'import sqlite3; db = sqlite3.connect("/data/access-logs.sqlite3"); print(*[row[0] for row in db.execute("SELECT payload FROM access_logs ORDER BY rowid DESC LIMIT 10")], sep=chr(10))'
```

## Use another broker

The default address, `kafka:9092`, works on the Compose network. To use another broker, set `KAFKA_ADDRESS` to a `host:port` address reachable from the web container and rerun `docker compose up --build`. [Broker configuration in app.py](./app.py)
