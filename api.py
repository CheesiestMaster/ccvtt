from datetime import datetime
import os
import jwt
from quart import Blueprint, g, jsonify, request
from sqlalchemy import select

from models import JWTToken


api = Blueprint('api', __name__)


@api.before_request
async def validate_token():
    token = request.headers.get('Authorization')
    if not token or not token.startswith('Bearer '):
        return jsonify({'error': 'Unauthorized'}), 401
    token = token.split(' ')[1]
    try:
        payload = jwt.decode(token, os.getenv('JWT_SECRET'), algorithms=['HS256'])
    except jwt.InvalidTokenError:
        return jsonify({'error': 'Unauthorized'}), 401
    token_record: JWTToken | None = await g.db_session.execute(select(JWTToken).where(JWTToken.token == token, JWTToken.expires_at > datetime.now())).scalar_one_or_none()
    if not token_record:
        return jsonify({'error': 'Unauthorized'}), 401
    g.user = token_record.user

@api.route('/v1/me')
async def me():
    return jsonify({'id': g.user.id, 'nickname': g.user.nickname, 'is_admin': g.user.is_admin})