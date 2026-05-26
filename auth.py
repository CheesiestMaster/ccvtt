import hashlib
import os
from datetime import datetime, timezone

import aiohttp
import jwt
from urllib.parse import quote

from quart import Blueprint, redirect, request, jsonify, url_for, g
from sqlalchemy.dialects.postgresql import insert

from models import User, JWTToken

auth = Blueprint('auth', __name__)

DISCORD_API = 'https://discord.com/api/v10'
DISCORD_AUTHORIZE_URL = 'https://discord.com/oauth2/authorize'
DISCORD_TOKEN_URL = f'{DISCORD_API}/oauth2/token'
DISCORD_REDIRECT_URI = os.getenv('DISCORD_REDIRECT_URI')
DISCORD_CLIENT_ID = os.getenv('DISCORD_CLIENT_ID')
DISCORD_CLIENT_SECRET = os.getenv('DISCORD_CLIENT_SECRET')
JWT_SECRET = os.getenv('JWT_SECRET')


def hash_ip(request) -> str:
    ip = request.headers.get('X-Forwarded-For', request.remote_addr).split(',')[0].strip()
    return hashlib.sha256(ip.encode()).hexdigest()

@auth.get('/')
async def index():
    return redirect(url_for('auth.discord_login'))


@auth.get('/discord')
async def discord_login():
    return redirect(
        f'{DISCORD_AUTHORIZE_URL}?client_id={DISCORD_CLIENT_ID}'
        f'&redirect_uri={DISCORD_REDIRECT_URI}'
        f'&response_type=code'
        f'&scope=identify'
    )


@auth.get('/discord/callback')
async def discord_callback():
    code = request.args.get('code')
    if not code:
        return jsonify({'error': 'missing code'}), 400

    async with aiohttp.ClientSession() as session:
        # Exchange code for token
        async with session.post(DISCORD_TOKEN_URL, data={
            'client_id': DISCORD_CLIENT_ID,
            'client_secret': DISCORD_CLIENT_SECRET,
            'grant_type': 'authorization_code',
            'code': code,
            'redirect_uri': DISCORD_REDIRECT_URI,
        }) as resp:
            if resp.status != 200:
                return jsonify({'error': 'failed to exchange code'}), 502
            discord_token = (await resp.json())['access_token']

        # Fetch Discord user
        async with session.get(f'{DISCORD_API}/users/@me', headers={
            'Authorization': f'Bearer {discord_token}'
        }) as resp:
            if resp.status != 200:
                return jsonify({'error': 'failed to fetch user'}), 502
            discord_user = await resp.json()

    user_id = int(discord_user['id'])
    username = discord_user['username']

    # Upsert user — preserve existing nickname, default to username on insert
    await g.db_session.execute(
        insert(User)
        .values(id=user_id, nickname=username)
        .on_conflict_do_nothing()
    )

    # Create JWTToken record first to get the DB-assigned id for jti
    token_record = JWTToken(
        user_id=user_id,
        ip_hash=hash_ip(request),
        token='pending',
    )
    g.db_session.add(token_record)
    await g.db_session.flush()  # populate token_record.id without committing

    signed = jwt.encode(
        {'sub': user_id, 'jti': token_record.id},
        JWT_SECRET,
        algorithm='HS256',
    )

    token_record.token = signed
    # Fragment is not sent to the server on navigation; client stores token for Bearer use.
    return redirect(f'{url_for("index")}#token={quote(signed, safe="")}')