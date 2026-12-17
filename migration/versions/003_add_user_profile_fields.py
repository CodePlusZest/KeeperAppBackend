"""Split user names and add an optional birthday.

Revision ID: 003
Revises: 002
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("first_name", sa.String(length=120), nullable=True))
    op.add_column("users", sa.Column("last_name", sa.String(length=120), nullable=True))
    op.add_column("users", sa.Column("birthday", sa.Date(), nullable=True))

    connection = op.get_bind()
    users = sa.table(
        "users",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String(length=120)),
        sa.column("first_name", sa.String(length=120)),
        sa.column("last_name", sa.String(length=120)),
    )
    for row in connection.execute(sa.select(users.c.id, users.c.name)).mappings():
        name_parts = (row["name"] or "").strip().split(maxsplit=1)
        connection.execute(
            users.update()
            .where(users.c.id == row["id"])
            .values(
                first_name=name_parts[0] if name_parts else "",
                last_name=name_parts[1] if len(name_parts) > 1 else "",
            )
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "first_name",
            existing_type=sa.String(length=120),
            nullable=False,
        )
        batch_op.alter_column(
            "last_name",
            existing_type=sa.String(length=120),
            nullable=False,
        )
        batch_op.drop_column("name")


def downgrade() -> None:
    op.add_column("users", sa.Column("name", sa.String(length=120), nullable=True))

    connection = op.get_bind()
    users = sa.table(
        "users",
        sa.column("id", sa.Uuid()),
        sa.column("first_name", sa.String(length=120)),
        sa.column("last_name", sa.String(length=120)),
        sa.column("name", sa.String(length=120)),
    )
    for row in connection.execute(
        sa.select(users.c.id, users.c.first_name, users.c.last_name)
    ).mappings():
        name = " ".join(part for part in (row["first_name"], row["last_name"]) if part)
        if len(name) > 120:
            raise RuntimeError("Cannot downgrade profile names longer than 120 characters.")
        connection.execute(
            users.update().where(users.c.id == row["id"]).values(name=name)
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("name", existing_type=sa.String(length=120), nullable=False)
        batch_op.drop_column("birthday")
        batch_op.drop_column("last_name")
        batch_op.drop_column("first_name")
