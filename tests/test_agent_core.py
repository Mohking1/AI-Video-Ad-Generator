from agent.core import Agent
from agent.models import JobStatus


def test_agent_job_creation_and_execution():
    agent = Agent(use_mock_providers=True)
    job = agent.create_job(
        product_type="Organic Cold Brew",
        brand_message="Smooth energy without the crash",
        target_audience="Software Engineers",
        ad_format="9:16",
        generate_multi_hooks=True,
    )
    assert job.status == JobStatus.QUEUED
    result = agent.execute_job(job)
    assert result.success is True
    assert len(result.variants) == 3
    assert all(v.output_path is not None for v in result.variants)
    assert job.status == JobStatus.COMPLETED
