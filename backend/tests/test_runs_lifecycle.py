"""Tests for run lifecycle: orphaned run cleanup and cancellation."""
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.db import AsyncSessionLocal
from app.jobs import cleanup_orphaned_runs
from app.main import app
from app.models import Job, Run


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_cleanup_orphaned_runs_marks_stuck_runs_failed():
    run_id = f"run_orphan_{uuid.uuid4().hex[:8]}"
    job_id = f"job_{uuid.uuid4().hex[:8]}"

    async with AsyncSessionLocal() as session:
        session.add(
            Run(
                id=run_id,
                name="Orphaned Test Run",
                status="running",
                question_count=5,
                runner_type="local",
                is_valid=True,
            )
        )
        session.add(
            Job(
                id=job_id,
                run_id=run_id,
                status="running",
                total_steps=5,
                current_step=2,
            )
        )
        await session.commit()

    await cleanup_orphaned_runs()

    async with AsyncSessionLocal() as session:
        r = (await session.execute(select(Run).where(Run.id == run_id))).scalar_one()
        j = (await session.execute(select(Job).where(Job.run_id == run_id))).scalar_one()
        assert r.status == "failed"
        assert r.is_valid is False
        assert r.invalid_reason == "Interrupted by server restart"
        assert r.finished_at is not None
        assert j.status == "failed"
        assert j.error_message == "Interrupted by server restart"

        await session.delete(j)
        await session.delete(r)
        await session.commit()


@pytest.mark.anyio
async def test_cancel_orphaned_run_updates_db_status():
    run_id = f"run_cancel_{uuid.uuid4().hex[:8]}"
    job_id = f"job_{uuid.uuid4().hex[:8]}"

    async with AsyncSessionLocal() as session:
        session.add(
            Run(
                id=run_id,
                name="Stuck Cancel Test Run",
                status="running",
                question_count=5,
                runner_type="local",
                is_valid=True,
            )
        )
        session.add(
            Job(
                id=job_id,
                run_id=run_id,
                status="running",
                total_steps=5,
                current_step=1,
            )
        )
        await session.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(f"/api/runs/{run_id}/cancel")
        assert res.status_code == 200
        assert res.json()["cancelled"] is True

    async with AsyncSessionLocal() as session:
        r = (await session.execute(select(Run).where(Run.id == run_id))).scalar_one()
        j = (await session.execute(select(Job).where(Job.run_id == run_id))).scalar_one()
        assert r.status == "cancelled"
        assert r.finished_at is not None
        assert j.status == "cancelled"

        await session.delete(j)
        await session.delete(r)
        await session.commit()
