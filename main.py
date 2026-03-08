#! /usr/bin/env python3
import logging

import asyncio
from quart import Quart
from dotenv import load_dotenv

from aioprom import start_server

load_dotenv()

app = Quart(__name__)
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    return 'Hello, World!'

@app.before_serving
async def start_prometheus_server():
    logger.info('Starting Prometheus server on port 9094')
    asyncio.create_task(start_server('127.0.0.1', 9094))

if __name__ == '__main__':
    app.run(debug=True, port=8000)