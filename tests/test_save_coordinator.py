"""Transaction ownership stays independent from SDL and application state."""
from concurrent.futures import Future
from types import SimpleNamespace

import pytest

from engine.save_job import SaveCoordinator


def test_single_owner_completion_document_identity_and_retry():
    futures=[Future(),Future()];calls=[]
    def submit(*args):
        calls.append(args)
        return futures[len(calls)-1]
    service=SaveCoordinator(SimpleNamespace(submit=submit))
    world=object();snapshot=object()
    arguments=dict(world=world,revision=10,generation=4,path='owned.json.gz',
        track_path=True,silent=False,started=1,capture_ms=2)
    job=service.start(snapshot,{},**arguments)
    assert job.belongs_to(world,4)
    assert not job.belongs_to(object(),4) and not job.belongs_to(world,5)
    assert calls[0][2] is snapshot
    assert service.take_completed() is None
    with pytest.raises(RuntimeError,match='already pending'):
        service.start(snapshot,{},**arguments)
    assert len(calls)==1
    futures[0].set_exception(OSError('disk unavailable'))
    assert service.take_completed() is job
    assert service.take_completed() is None and service.pending is None
    with pytest.raises(OSError,match='disk unavailable'):job.future.result()
    retry=service.start(snapshot,{},**arguments)
    futures[1].set_result('saved')
    assert service.take_completed() is retry
    assert retry.future.result()=='saved'


def test_submission_failure_does_not_leave_a_phantom_transaction():
    def fail(*args):raise RuntimeError('executor closed')
    service=SaveCoordinator(SimpleNamespace(submit=fail))
    with pytest.raises(RuntimeError,match='executor closed'):
        service.start(object(),{},world=object(),revision=1,generation=0,path='x',
            track_path=False,silent=True,started=0,capture_ms=0)
    assert service.pending is None


def test_shutdown_drains_existing_worker_without_allocating_an_unused_one():
    service=SaveCoordinator();service.shutdown();assert service.executor is None
    calls=[];service.executor=SimpleNamespace(shutdown=lambda **kw:calls.append(kw))
    service.shutdown();assert calls==[{'wait':True}]
