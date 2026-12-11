"""V2.0 initial PostgreSQL schema (29 tables) and baseline role/app seed.

Revision ID: 0001_v2_initial
Revises:
Create Date: 2026-12-11
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import backend.app.models  # noqa: F401
from backend.app.database.base import Base

revision: str = "0001_v2_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)

    op.execute(
        sa.text(
            "INSERT INTO roles (name, description, created_at, updated_at) "
            "VALUES ('investor', 'Standard non-custodial vault investor', NOW(), NOW()), "
            "('admin', 'Platform operations and compliance administrator', NOW(), NOW()) "
            "ON CONFLICT (name) DO NOTHING;"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO blockchain_applications (id, app_id, network, version, app_address, creator_address, is_active, is_legacy, created_at, updated_at) "
            "VALUES ('11111111-1111-4111-8111-111111111757', 757858796, 'testnet', 'legacy_v1', "
            "'RNRHO5XARLL5HD52OLMTYCNTXT4ZGDXICPBH2GFTRR3WLCS6RHOWEEGEEE', "
            "'DPQUPYYFAO3652AJVKYMIEJDH6YXH3VF7MGI2DEIOREYUYJNINM7ID62EE', true, true, NOW(), NOW()) "
            "ON CONFLICT (app_id, network) DO NOTHING;"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
