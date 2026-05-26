#! /usr/bin/env python3
from asyncio.queues import Queue


import logging
import os
import asyncio
import time

from prometheus_client import Histogram, Counter
from quart import Quart, Response, current_app, g, request, websocket as ws, render_template
from dotenv import load_dotenv
from asyncio import Queue
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from aioprom import start_server
from auth import auth
from api import api

load_dotenv()

app = Quart(__name__)
logger = logging.getLogger(__name__)

logger.setLevel(logging.DEBUG)

handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - [%(levelname)s] - %(message)s'))
logger.addHandler(handler)

http_request_duration_seconds = Histogram('ccvtt_http_request_duration_seconds', 'Duration of HTTP requests', ['method', 'endpoint', 'status'])
http_status_total = Counter('ccvtt_http_status_total', 'Total number of HTTP responses', ['method', 'endpoint', 'status'])
http_teardown_exceptions_total = Counter('ccvtt_http_teardown_exceptions_total', 'Total number of HTTP teardown exceptions', ['exception'])

app.register_blueprint(auth, url_prefix='/auth')
app.register_blueprint(api, url_prefix='/api')

app.config['TEMPLATES_AUTO_RELOAD'] = True

@app.route('/')
async def index():
    return (await render_template('index.html')), 200, {'Cache-Control': 'no-cache, no-store, must-revalidate', 'Pragma': 'no-cache', 'Expires': '0'}


clients: set[Queue[bytes]] = set[Queue[bytes]]()

@app.websocket('/ws/chat')
async def websocket():
    logger.info("New websocket connection established")
    queue = Queue()
    clients.add(queue)
    logger.info(f"Client added. Total clients: {len(clients)}")
    in_task = asyncio.create_task(ws.receive())
    out_task = asyncio.create_task(queue.get())
    try:
        while True:
            done, _ = await asyncio.wait([in_task, out_task], return_when=asyncio.FIRST_COMPLETED)
            if in_task in done:
                data = in_task.result()
                logger.debug(f"Received data from client: {data!r}")
                for client in clients:
                    client.put_nowait(data)
                logger.info(f"Broadcasted message to {len(clients)} clients.")
                in_task = asyncio.create_task(ws.receive())
            if out_task in done:
                messages = [out_task.result()]
                while not queue.empty():
                    messages.append(queue.get_nowait())
                logger.debug(f"Sending messages to client: {messages!r}")
                await ws.send('['+',\n'.join(messages)+']')
                out_task = asyncio.create_task(queue.get())
    except Exception as e:
        logger.error(f"Exception in websocket connection: {e}", exc_info=True)
    finally:
        clients.discard(queue)
        logger.info(f"Client disconnected. Remaining clients: {len(clients)}")
        in_task.cancel()
        out_task.cancel()
        return

@app.before_serving
async def start_prometheus_server():
    logger.info('Starting Prometheus server on port 9094')
    current_app.prom_task = asyncio.create_task(start_server(os.getenv('PROMETHEUS_HOST'), int(os.getenv('PROMETHEUS_PORT'))))

@app.before_serving
async def setup_database():
    current_app.db_engine = create_async_engine(os.getenv('RUNTIME_DATABASE_URL'))
    current_app.db_session = async_sessionmaker(bind=current_app.db_engine, class_=AsyncSession, expire_on_commit=False)

@app.after_serving
async def cleanup():
    await current_app.db_engine.dispose()
    if getattr(current_app, 'prom_task', None):
        current_app.prom_task.cancel()
        try:
            await current_app.prom_task
        except asyncio.CancelledError:
            pass

@app.before_request
async def setup_request():
    g.db_session = current_app.db_session()
    g.start_time = time.monotonic()

@app.after_request
async def capture_metrics(response: Response):
    duration = time.monotonic() - g.start_time
    http_request_duration_seconds.labels(method=request.method, endpoint=request.endpoint if request.endpoint else 'unknown', status=response.status_code).observe(duration)
    http_status_total.labels(method=request.method, endpoint=request.endpoint if request.endpoint else 'unknown', status=response.status_code).inc()
    return response

@app.teardown_request
async def teardown_request(exception: Exception | None):
    if exception:
        http_teardown_exceptions_total.labels(exception=type(exception).__name__).inc()
        await g.db_session.rollback()
    else:
        await g.db_session.commit()
    await g.db_session.close()

if __name__ == '__main__':
    app.run(host=os.getenv('HTTP_HOST'), port=int(os.getenv('HTTP_PORT')))