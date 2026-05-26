from __future__ import annotations
from datetime import datetime
from sqlalchemy import BigInteger, Boolean, DateTime, FetchedValue, ForeignKey, MetaData, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    """
    Abstract base for all SQLAlchemy models. Provides naming conventions for
    indexes and constraints, and default __repr__, __hash__, and __eq__.
    """

    __abstract__ = True

    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_label)s",
        "ck": "ck_%(table_name)s_%(column_0_label)s",
        "fk": "fk_%(table_name)s_%(column_0_label)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s"
    })

    def __repr__(self):
        class_name = self.__class__.__name__
        # Correctly access primary key columns
        primary_keys = ", ".join(
            [f"{key}={getattr(self, key)!r}" for key in self.__table__.primary_key.columns.keys()] # type: ignore
        )
        return f"<{class_name}({primary_keys})>"

    __str__ = __repr__

    def __hash__(self):
        return hash(repr(self))

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        return repr(self) == repr(other)

class User(Base):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False) # discord snowflake since we are using discord oauth2
    nickname: Mapped[str] = mapped_column(String(20), nullable=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('false'))
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('false'))
    is_bot: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('false'))

    jwt_tokens: Mapped[list[JWTToken]] = relationship(back_populates='user', lazy='selectin', cascade='all, delete-orphan')
    created_rooms: Mapped[list[Room]] = relationship(
        back_populates='creator',
        lazy='select',
        foreign_keys='Room.creator_id',
    )
    game_master_rooms: Mapped[list[Room]] = relationship(
        back_populates='game_master',
        lazy='select',
        foreign_keys='Room.game_master_id',
    )
    chat_messages: Mapped[list[ChatMessage]] = relationship(back_populates='user', lazy='select')

class JWTToken(Base):
    __tablename__ = 'jwt_tokens'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=text("NOW() + INTERVAL '30 days'"))
    token: Mapped[str] = mapped_column(String(255), nullable=False)

    user: Mapped[User] = relationship(back_populates='jwt_tokens', lazy='joined')

class ChatMessage(Base):
    __tablename__ = 'chat_messages'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=text("NOW()"))
    room_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('rooms.id', ondelete='RESTRICT'), nullable=False)

    user: Mapped[User] = relationship(back_populates='chat_messages', lazy='joined')
    room: Mapped[Room] = relationship(back_populates='chat_messages', lazy='joined')

class Room(Base):
    __tablename__ = 'rooms'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('true'))
    creator_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    game_master_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id', ondelete='RESTRICT'), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=text("NOW()"), server_onupdate=FetchedValue())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=text("NOW()"), server_onupdate=FetchedValue())

    chat_messages: Mapped[list[ChatMessage]] = relationship(back_populates='room', lazy='select')
    creator: Mapped[User] = relationship(
        back_populates='created_rooms',
        foreign_keys=[creator_id],
        lazy='joined',
        overlaps='game_master',
    )
    game_master: Mapped[User] = relationship(
        back_populates='game_master_rooms',
        foreign_keys=[game_master_id],
        lazy='joined',
        overlaps='creator',
    )