"""initial schema

Revision ID: 20260401_0001
Revises:
Create Date: 2026-04-01 15:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260401_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


user_role_enum = sa.Enum("chief", "member", name="userrole")
expedition_status_enum = sa.Enum("draft", "ready", "active", "finished", name="expeditionstatus")
member_state_enum = sa.Enum("invited", "confirmed", name="memberstate")


def upgrade() -> None:
    bind = op.get_bind()
    user_role_enum.create(bind, checkfirst=True)
    expedition_status_enum.create(bind, checkfirst=True)
    member_state_enum.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=False)
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)

    op.create_table(
        "expeditions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", expedition_status_enum, nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("chief_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["chief_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_expeditions_chief_id"), "expeditions", ["chief_id"], unique=False)
    op.create_index(op.f("ix_expeditions_id"), "expeditions", ["id"], unique=False)

    op.create_table(
        "expedition_members",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("expedition_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("state", member_state_enum, nullable=False),
        sa.Column("invited_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["expedition_id"], ["expeditions.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("expedition_id", "user_id", name="uq_expedition_member"),
    )
    op.create_index(op.f("ix_expedition_members_expedition_id"), "expedition_members", ["expedition_id"], unique=False)
    op.create_index(op.f("ix_expedition_members_id"), "expedition_members", ["id"], unique=False)
    op.create_index(op.f("ix_expedition_members_user_id"), "expedition_members", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_expedition_members_user_id"), table_name="expedition_members")
    op.drop_index(op.f("ix_expedition_members_id"), table_name="expedition_members")
    op.drop_index(op.f("ix_expedition_members_expedition_id"), table_name="expedition_members")
    op.drop_table("expedition_members")

    op.drop_index(op.f("ix_expeditions_id"), table_name="expeditions")
    op.drop_index(op.f("ix_expeditions_chief_id"), table_name="expeditions")
    op.drop_table("expeditions")

    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    member_state_enum.drop(bind, checkfirst=True)
    expedition_status_enum.drop(bind, checkfirst=True)
    user_role_enum.drop(bind, checkfirst=True)
