"""Four camera sides must retain every exposed source face, including cutaways."""
from itertools import product
import blocFantome as app
from domain.world_catalog import WorldCatalog
from engine.world import World
from types import SimpleNamespace


def test_every_side_combination_and_transparent_neighbor():
    bt=app.BlockType
    catalog=WorldCatalog(bt,bt.AIR,bt.WATER,bt.LAVA,bt.OBSIDIAN,bt.COBBLESTONE,bt.STONE,app.BLOCK_DEFINITIONS)
    sides=((3,2,2),(1,2,2),(2,3,2),(2,1,2)) # east, west, north, south
    camera_faces=((0,2),(0,3),(1,3),(1,2))
    for transparent in (bt.AIR,bt.GLASS,bt.WATER):
        for open_faces in product((False,True),repeat=4):
            world=World(5,5,5,catalog=catalog)
            world.setBlock(2,2,2,bt.STONE);world.setBlock(2,2,3,bt.STONE)
            for position,exposed in zip(sides,open_faces):
                world.setBlock(*position,transparent if exposed else bt.STONE)
            expected=tuple(r for r,faces in enumerate(camera_faces) if any(open_faces[f] for f in faces))
            assert tuple(world._surfaceViewsForPosition((2,2,2)))==expected
            world.setBlock(2,2,3,bt.AIR)
            assert tuple(world._surfaceViewsForPosition((2,2,2)))==(0,1,2,3)


def test_connected_glass_index_matches_every_neighbor_and_rotation():
    bt=app.BlockType
    catalog=WorldCatalog(bt,bt.AIR,bt.WATER,bt.LAVA,bt.OBSIDIAN,bt.COBBLESTONE,bt.STONE,app.BLOCK_DEFINITIONS)
    neighbors=((2,2,3),(2,2,1),(2,3,2),(2,1,2),(3,2,2),(1,2,2))
    sides=(((0,1),(1,0)),((1,0),(0,-1)),((0,-1),(-1,0)),((-1,0),(0,1)))
    world=World(5,5,5,catalog=catalog)
    probe=SimpleNamespace(world=world,renderer=SimpleNamespace(viewRotation=0))
    for present in product((False,True),repeat=6):
        for position,exists in zip(neighbors,present):world.setBlock(*position,bt.GLASS if exists else bt.STONE)
        for rotation,(dy,dx) in enumerate(sides):
            probe.renderer.viewRotation=rotation
            positions=((2,2,3),(2,2,1),(2+dy[0],2+dy[1],2),(2-dy[0],2-dy[1],2),
                       (2+dx[0],2+dx[1],2),(2-dx[0],2-dx[1],2))
            expected=sum(1<<i for i,p in enumerate(positions) if world.blocks.get(p)==bt.GLASS)
            assert app.BlocFantome._clearGlassNeighborMask(probe,2,2,2)==expected
    for position in neighbors:world.setBlock(*position,bt.AIR)
    assert app.BlocFantome._clearGlassNeighborMask(probe,2,2,2)==0


def test_large_screen_plan_matches_accepted_water_glass_and_pixel_boundaries():
    import ast
    import random
    import subprocess
    from pathlib import Path
    from engine.renderer import IsometricRenderer
    from engine.world_view import WorldViewGeometry
    source=subprocess.check_output(['git','show','85b0f465:Code/blocFantome.py'],cwd=Path(__file__).resolve().parents[1]).decode('utf-8')
    cls=next(n for n in ast.parse(source).body if isinstance(n,ast.ClassDef) and n.name=='BlocFantome')
    method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_visibleScreenRenderPlan')
    namespace=dict(app.__dict__);exec(compile(ast.Module(body=[method],type_ignores=[]),'accepted-3.1-culling','exec'),namespace)
    accepted=namespace['_visibleScreenRenderPlan']
    rng=random.Random(3201);bt=app.BlockType
    points=[(rng.randrange(64),rng.randrange(64),rng.randrange(32)) for _ in range(5000)]
    blocks={p:rng.choice((bt.STONE,bt.WATER,bt.GLASS)) for p in points}
    items=tuple((i,*p,blocks[p]) for i,p in enumerate(points))
    world=SimpleNamespace(revision=1,occupiedBounds=None,blocks=blocks,
        blockTypePositions={bt.GLASS:{p for p,v in blocks.items() if v==bt.GLASS}},
        getBlockProperties=lambda *p:SimpleNamespace(sourceCapture='original') if sum(p)%2 else None)
    probe=SimpleNamespace(world=world,renderer=IsometricRenderer(600.5,400.5),
        sceneMetadata={'water_cutaway':True},_visibleOrderCacheKey=('order',1),
        _visibleOrderOccluded=3,_worldSurfaceMargin=64,_worldViewGeometry=WorldViewGeometry(),
        _visibleBlocksInDrawOrder=lambda:items,_worldViewportRight=lambda:900)
    probe._clearGlassNeighborMask=app.BlocFantome._clearGlassNeighborMask.__get__(probe)
    probe._clearGlassFaceMask=app.BlocFantome._clearGlassFaceMask.__get__(probe)
    for revision in (1,2):
        world.revision=revision
        if revision==2:items=tuple((i,x+1,y,z,b) for i,x,y,z,b in items)
        for rotation in range(4):
            probe.renderer.setViewRotation(rotation)
            for zoom in (.085,.5,1.375):
                probe.zoomLevel=zoom;probe.renderer.setZoom(zoom)
                probe._screenCullAnchorOffset=None;probe._screenPlanCacheKey=None
                expected=accepted(probe)
                probe._screenCullAnchorOffset=None;probe._screenPlanCacheKey=None
                assert app.BlocFantome._visibleScreenRenderPlan(probe)==expected
                assert probe._worldViewGeometry.retained_bytes<=8*1024**2
