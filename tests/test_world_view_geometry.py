"""Culling equivalence against the accepted scalar projector and bounded lifetime."""
import gc
import random
import weakref

import pytest

from engine.renderer import IsometricRenderer, ProjectionMetrics
from engine.world_view import ProjectionState, WorldViewGeometry, select_draw_items


def view(renderer):
    return ProjectionState(renderer.viewRotation, renderer._tileWHalf,
                           renderer._tileHHalf, renderer._blockH,
                           renderer.offsetX, renderer.offsetY)


@pytest.mark.parametrize("metrics", [ProjectionMetrics(), ProjectionMetrics(16, 8, 11)])
def test_indices_match_scalar_pixels_in_original_order(metrics):
    rng = random.Random(3200)
    points = [(rng.randrange(-256, 257), rng.randrange(-256, 257), rng.randrange(-64, 257))
              for _ in range(5000)]
    items = [(0, *point, None) for point in points]
    geometry = WorldViewGeometry()
    geometry.begin_revision(("document", 1))
    renderer = IsometricRenderer(0, 0, metrics)
    for rotation in range(4):
        renderer.setViewRotation(rotation)
        for zoom in (.01, .025, .085, .22, .5, 1.0, 1.375):
            renderer.setZoom(zoom)
            for offset in ((-.5, .5), (600.25, 400.75), (-300.125, 160.5)):
                renderer.setOffset(*offset)
                bounds = (-512, -512, 1712, 1312)
                expected = []
                for index, point in enumerate(points):
                    x, y = renderer.worldToScreen(*point)
                    if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                        expected.append(index)
                assert geometry.visible_indices("order", items, view(renderer), bounds) == expected


def test_inclusive_boundaries_and_nearest_even_ties():
    geometry = WorldViewGeometry()
    points = [(0, x, 0, 0, None) for x in range(-5, 6)]
    renderer = IsometricRenderer(.5, -.5, ProjectionMetrics(2, 2, 1))
    renderer.setZoom(.5)
    for bounds in [(-1, -1, 1, 1), (0, 0, 0, 0), (-2, -3, 3, 2)]:
        expected = [i for i, item in enumerate(points)
                    if bounds[0] <= renderer.worldToScreen(*item[1:4])[0] <= bounds[2]
                    and bounds[1] <= renderer.worldToScreen(*item[1:4])[1] <= bounds[3]]
        assert geometry.visible_indices("order", points, view(renderer), bounds) == expected


def test_revision_releases_previous_buffers_and_budget_limits_admission():
    geometry = WorldViewGeometry(byte_budget=100)
    geometry.begin_revision((1, 1))
    points = [(0, i, 0, 0, None) for i in range(3)]
    first = geometry.coordinates("first", points)
    reference = weakref.ref(first)
    del first
    geometry.coordinates("second", points)
    gc.collect()
    assert reference() is None  # 72-byte arrays cannot both fit the 100-byte budget.
    assert geometry.retained_bytes == 72
    geometry.begin_revision((1, 2))
    assert geometry.retained_bytes == 0 and not geometry._coordinates
    geometry.coordinates("large", points * 3)
    assert geometry.retained_bytes == 0


def test_empty_and_unsafe_coordinates_use_defined_paths():
    geometry = WorldViewGeometry()
    renderer = IsometricRenderer(0, 0)
    assert geometry.visible_indices("empty", [], view(renderer), (0, 0, 100, 100)) == []
    assert geometry.visible_indices("huge", [(0, 2**60, 1, 0, None)],
                                    view(renderer), (0, 0, 100, 100)) is None


def test_visible_selection_traverses_segmented_orders_once_without_indexing():
    class Segmented:
        def __init__(self):self.visited=0
        def __getitem__(self,index):raise AssertionError('Selection must not index each segment')
        def __iter__(self):
            for segment in (range(100),range(100,1000),range(1000,5000)):
                for item in segment:
                    self.visited+=1
                    yield item
    order=Segmented()
    assert list(select_draw_items(order,[0,99,100,999,2001]))==[0,99,100,999,2001]
    assert order.visited==2002
    empty=Segmented();assert list(select_draw_items(empty,[]))==[] and empty.visited==0


def test_incremental_projection_reuses_exact_columns_and_invalidates_camera_and_revision():
    geometry=WorldViewGeometry(4096)
    renderer=IsometricRenderer(20.5,30.5)
    points=[(i,i-8,i%3,i%5,None) for i in range(16)]
    calls=[]
    def items():calls.append(True);return points
    geometry.begin_revision(('world',1))
    expected=renderer.worldToScreenBatch(points,draw_items=True,columns=True)
    first=geometry.projected_columns(('camera',0,16),items,renderer.worldToScreenBatch)
    assert first==expected
    assert geometry.projected_columns(('camera',0,16),items,renderer.worldToScreenBatch) is first
    assert len(calls)==1 and 0<geometry.retained_bytes<=4096
    renderer.setViewRotation(1)
    turned=geometry.projected_columns(('turned',0,16),items,renderer.worldToScreenBatch)
    assert turned==renderer.worldToScreenBatch(points,draw_items=True,columns=True)
    assert turned!=first and len(calls)==2
    geometry.begin_revision(('world',2));assert geometry.retained_bytes==0
    geometry.projected_columns(('turned',0,16),items,renderer.worldToScreenBatch)
    assert len(calls)==3
    geometry.coordinates('large admitted coordinates', points * 8)
    assert geometry.retained_bytes<=4096
    geometry.projected_columns(('turned',0,16),items,renderer.worldToScreenBatch)
    assert len(calls)==4 and geometry.retained_bytes<=4096
    tiny=WorldViewGeometry(1)
    assert tiny.projected_columns('too large',items,renderer.worldToScreenBatch)==turned
    assert tiny.retained_bytes==0
