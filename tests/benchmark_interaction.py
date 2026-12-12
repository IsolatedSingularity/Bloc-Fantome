"""SDL event/action receipt through the final complete presented world frame.

Use --compare-accepted-source for alternating renderer methods in one process,
or run separate baseline/candidate checkouts with the same arguments. Shared-
process RSS is not an independent baseline/candidate memory comparison.
This measures synthetic event receipt to SDL presentation, not physical input or
display scanout. Cache-cold means application caches, not the OS filesystem cache.
"""
from __future__ import annotations

import argparse
import ast
import cProfile
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import pstats
import statistics
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch


def distribution(samples):
    ordered = sorted(samples)
    return dict(samples_ms=samples, median_ms=statistics.median(ordered),
                p95_ms=ordered[math.ceil(.95 * len(ordered)) - 1], max_ms=ordered[-1])


def resources():
    if os.name != "nt":
        return {"unavailable": "Windows working-set/handle sampler"}
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ("peak_rss", "rss", "peak_paged", "paged",
                                               "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    handle = kernel.GetCurrentProcess()
    count = Counters(); count.cb = ctypes.sizeof(count)
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(count), count.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    handles = wintypes.DWORD()
    kernel.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    if not kernel.GetProcessHandleCount(handle, ctypes.byref(handles)):
        raise ctypes.WinError(ctypes.get_last_error())
    class ThreadEntry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD),
                    ("thread_id", wintypes.DWORD), ("owner", wintypes.DWORD),
                    ("priority", wintypes.LONG), ("delta", wintypes.LONG), ("flags", wintypes.DWORD)]
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Thread32First.argtypes = kernel.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = kernel.CreateToolhelp32Snapshot(4, 0)  # TH32CS_SNAPTHREAD
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    os_threads = 0
    try:
        entry = ThreadEntry(); entry.size = ctypes.sizeof(entry)
        if not kernel.Thread32First(snapshot, ctypes.byref(entry)):
            raise ctypes.WinError(ctypes.get_last_error())
        while True:
            if entry.owner == os.getpid():
                os_threads += 1
            if not kernel.Thread32Next(snapshot, ctypes.byref(entry)):
                if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                    raise ctypes.WinError(ctypes.get_last_error())
                break
    finally:
        kernel.CloseHandle(snapshot)
    import threading
    return dict(rss_bytes=count.rss, peak_rss_bytes=count.peak_rss,
                handles=handles.value, os_threads=os_threads, python_threads=threading.active_count())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--viewport", default="1200x800")
    parser.add_argument("--driver", choices=("windows", "dummy"), default="windows")
    parser.add_argument("--fallback", action="store_true")
    parser.add_argument("--compare-accepted-source", type=Path)
    parser.add_argument("--storage-receipt", type=Path, required=True)
    parser.add_argument("--secondary-viewport", action="store_true",
                        help="Check camera/edit equivalence without repeating load timing or profiling")
    parser.add_argument("--scenes", nargs="*", default=["ancient_city_121", "trial_chamber_121", "ocean_monument_1161", "small"])
    args = parser.parse_args()
    if args.repetitions < 5:
        parser.error("At least five repetitions are required")
    root = args.repository.resolve(); out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    import importlib.util
    spec = importlib.util.spec_from_file_location("recovery_budget", root / "Code/tools/reset_export.py")
    budget = importlib.util.module_from_spec(spec); spec.loader.exec_module(budget)
    storage_before = budget.require_budget(args.storage_receipt, 256 * 1024**2)
    temporary = tempfile.TemporaryDirectory(prefix="interaction-cache-", dir=out)
    cache_root = Path(temporary.name)
    for name in ("localappdata", "appdata", "temp"):
        (cache_root / name).mkdir()
    os.environ.update(LOCALAPPDATA=str(cache_root / "localappdata"), APPDATA=str(cache_root / "appdata"),
                      TEMP=str(cache_root / "temp"), TMP=str(cache_root / "temp"))
    cold_cache = None
    os.environ["SDL_VIDEODRIVER"] = args.driver
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    if args.fallback:
        os.environ["BLOC_FANTOME_DISABLE_NATIVE"] = "1"
    sys.path.insert(0, str(root / "Code"))
    import pygame
    import blocFantome as b
    from importlib.metadata import version
    from engine import biome_capture
    from engine.native_acceleration import backend_name
    from engine.world_catalog import WORLD_ENTRIES
    width, height = map(int, args.viewport.split("x"))
    report = dict(environment=dict(python=sys.version, pygame=pygame.version.ver,
                  numpy=version("numpy"), soundfile=version("soundfile"),
                  platform=platform.platform(), viewport=[width, height], driver=args.driver,
                  backend=backend_name(), revision=subprocess.check_output(
                      ["git", "rev-parse", "HEAD"], cwd=root).decode().strip()),
                  timing_boundary="synthetic SDL event/action receipt through final complete SDL presentation",
                  physical_input=False, display_scanout_measured=False, os_file_cache_cold=False,
                  scenes=[], complete=False)
    report["environment"]["source_hashes"] = {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in ("Code/blocFantome.py", "Code/engine/renderer.py", "Code/engine/world.py",
                     "Code/engine/world_snapshot.py", "Code/engine/world_loading.py",
                     "Code/engine/save_job.py", "Code/engine/world_view.py")
        if (root / name).exists()
    }
    report["environment"]["harness_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["storage_before"] = storage_before
    methods = ("_renderWorld", "_visibleScreenRenderPlan", "_clearGlassNeighborMask")
    variants = {"candidate": {name: getattr(b.BlocFantome, name) for name in methods}}
    projectors = {"candidate": b.IsometricRenderer.worldToScreenBatch}
    if args.compare_accepted_source:
        source = args.compare_accepted_source.read_text(encoding="utf-8-sig")
        cls = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "BlocFantome")
        namespace = dict(b.__dict__)
        for method in methods:
            fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == method)
            exec(compile(ast.Module(body=[fn], type_ignores=[]), "accepted-3.1-renderer", "exec"), namespace)
        variants["accepted"] = {name: namespace[name] for name in methods}
        renderer_path = args.compare_accepted_source.parent / "engine/renderer.py"
        renderer_source = renderer_path.read_text(encoding="utf-8-sig")
        renderer_cls = next(n for n in ast.parse(renderer_source).body if isinstance(n, ast.ClassDef) and n.name == "IsometricRenderer")
        projection = next(n for n in renderer_cls.body if isinstance(n, ast.FunctionDef) and n.name == "worldToScreenBatch")
        renderer_ns = dict(vars(sys.modules[b.IsometricRenderer.__module__]))
        exec(compile(ast.Module(body=[projection], type_ignores=[]), "accepted-3.1-projector", "exec"), renderer_ns)
        projectors["accepted"] = renderer_ns["worldToScreenBatch"]
        report["accepted_renderer_sha256"] = hashlib.sha256(renderer_path.read_bytes()).hexdigest()
        report["accepted_source_sha256"] = hashlib.sha256(args.compare_accepted_source.read_bytes()).hexdigest()
        report["comparison"] = "Alternating accepted/candidate renderer methods; shared unchanged dependencies, assets, event handlers and process. One untimed warmup per variant."
        report["memory_comparison_limit"] = "Shared-process RSS includes both variants; retained coordinate bytes are reported separately."
    report_path = out / "results.json"
    def save_report():
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    with patch.object(b, "APP_CONFIG_FILE", str(out / "preferences.json")), \
         patch.object(b, "SAVES_DIR", str(out / "saves")), \
         patch.object(b, "DERIVED_WORLD_CACHE_DIR", str(out / "cache")), \
         patch.object(b.BlocFantome, "_saveAppConfig"), \
         patch.object(b.TutorialScreen, "_saveConfig"):
        app = b.BlocFantome()
        app.autoSaveEnabled = False; app.tutorialScreen.visible = False
        app.worldCenteredRotation = True; app.musicMuted = True; app.effectsMuted = True
        app.effectsVolume = 0
        def select_variant(label):
            for name, method in variants[label].items():
                # Window dimensions are mutable module globals. The extracted
                # accepted methods must see the same resized viewport as the
                # current application, rather than their import-time defaults.
                method.__globals__["WINDOW_WIDTH"] = b.WINDOW_WIDTH
                method.__globals__["WINDOW_HEIGHT"] = b.WINDOW_HEIGHT
                setattr(app, name, method.__get__(app))
            app.renderer.worldToScreenBatch = projectors[label].__get__(app.renderer)
            app._invalidateViewCaches()
            # Each renderer must produce its own pixels. A shared cached biome
            # surface would hide a regression and turn this into a cache lookup.
            app._biomeViewSurfaces.clear()
        try:
            assert app.assetManager.loadAllAssets()
            app._applyWindowSize(width, height)
            report["environment"]["sdl_driver"] = pygame.display.get_driver()
            report["environment"]["sdl_version"] = pygame.get_sdl_version()
            if os.name == "nt" and args.driver == "windows":
                from ctypes import wintypes
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                user32.GetDpiForWindow.argtypes = [wintypes.HWND]
                user32.GetDpiForWindow.restype = wintypes.UINT
                dpi = user32.GetDpiForWindow(pygame.display.get_wm_info()["window"])
                if not dpi:
                    raise RuntimeError("Native window DPI could not be read")
                report["environment"]["window_dpi"] = dpi
            report["environment"]["projection"] = vars(app.renderer.metrics)
            point = [width // 2, height // 2]
            def complete():
                deadline = time.perf_counter() + 120
                frames = 0
                while time.perf_counter() < deadline:
                    app._pollWorldLoad()
                    app._render()  # Includes production _presentFrame / SDL flip.
                    frames += 1
                    if app.pendingWorldLoad is None and app._worldSurfaceBuild is None:
                        # Compose the entire final frame, not just the last world batch.
                        app._render()
                        assert app._worldSurfaceBuild is None
                        return frames + 1
                    pygame.event.pump()
                    time.sleep(.001)
                raise AssertionError("Final complete frame timed out")
            def events(items, mods=0):
                pygame.event.clear()
                for event in items:
                    pygame.event.post(event)
                with patch.object(pygame.mouse, "get_pos", lambda: tuple(point)), \
                     patch.object(pygame.key, "get_mods", lambda: mods):
                    app._handleEvents()
            def key(code):
                events([pygame.event.Event(pygame.KEYDOWN, key=code, mod=0)])
            def camera_action(action):
                def camera():
                    return (app.zoomLevel, app.renderer.viewRotation,
                            app.renderer.offsetX, app.renderer.offsetY)
                before = camera()
                action()
                assert camera() != before, "Camera input was not handled"
            def fit_setup():
                app.renderer.setViewRotation(0)
                app._fitWorldToViewport(notify=False)
                app._worldTransitionKind = None
                complete()
            def record_action(row, name, action, setup=None, teardown=None, validate=None):
                stats = {label: dict(samples=[], frames=[], memory=[], rgba=[]) for label in variants}
                for index in range(args.repetitions + 1):
                    order = list(variants) if index % 2 else list(reversed(variants))
                    pair = []
                    pair_surfaces = []
                    pair_states = []
                    for label in order:
                        select_variant(label)
                        if setup:
                            setup()
                        started = time.perf_counter()
                        action()
                        frame_count = complete()
                        elapsed = (time.perf_counter() - started) * 1000
                        if validate:
                            validate()
                        surface = app._worldSurfaceCache
                        rgba = hashlib.sha256(pygame.image.tobytes(surface, "RGBA")).hexdigest() if surface else None
                        pair.append(rgba)
                        pair_surfaces.append(surface.copy() if surface else None)
                        pair_states.append(dict(variant=label, camera=(app.zoomLevel, app.renderer.viewRotation,
                            app.renderer.offsetX, app.renderer.offsetY), surface_offset=app._worldSurfaceCacheOffset,
                            surface_key=repr(app._worldSurfaceCacheKey), stats=app.renderStats))
                        if index:
                            s = stats[label]; s["samples"].append(elapsed); s["frames"].append(frame_count)
                            s["memory"].append(resources()); s["rgba"].append(rgba)
                        if teardown:
                            undo_ms = teardown()
                            if name in ("placement", "removal") and index:
                                row.setdefault("undo_samples", {}).setdefault(label, []).append(undo_ms)
                    if len(pair) > 1:
                        if pair[0] != pair[1]:
                            for state, surface in zip(pair_states, pair_surfaces):
                                if surface is not None:
                                    pygame.image.save(surface, out / f"mismatch-{row['scene']}-{name}-{state['variant']}.png")
                            (out / 'mismatch.json').write_text(json.dumps(pair_states, indent=2))
                        assert pair[0] == pair[1], f"World RGBA differs: {row['scene']} {name} {index}"
                row["actions"][name] = {label: dict(distribution(s["samples"]), frames=s["frames"],
                    resources=s["memory"], rgba=s["rgba"]) for label, s in stats.items()}
                generated = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
                assert generated <= 256 * 1024**2, "Stop: benchmark artifact allowance exceeded"
                save_report()
            with patch.object(pygame.mouse, "get_pos", lambda: tuple(point)):
                for scene in args.scenes:
                    small = scene == "small"
                    path = root / ("Code/saves/build_20260124_140009.json.gz" if small else f"Code/worlds/{scene}.json.gz")
                    entry = next((e for e in WORLD_ENTRIES if e.scene_id == scene), None)
                    if not small and entry is None:
                        raise ValueError(f"Unknown benchmark scene: {scene}")
                    row = dict(scene=scene, source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), actions={})
                    report["scenes"].append(row)
                    def load():
                        app.workshop.error = ""
                        if small:
                            assert app._loadBuildingFromPath(str(path), silent=True)
                        else:
                            app._handleWorldLibraryAction(("open", entry))
                    def confirm_load():
                        assert not app.workshop.error, app.workshop.error
                        if not small:
                            assert app.tooltipText.startswith("Opened " + entry.name), app.tooltipText
                    cold_index = [0]
                    def cold_setup():
                        nonlocal cold_cache
                        cold_index[0] += 1
                        if cold_cache is not None:
                            cold_cache.cleanup()
                        cold_cache = tempfile.TemporaryDirectory(prefix="cold-", dir=cache_root)
                        b.DERIVED_WORLD_CACHE_DIR = cold_cache.name
                        biome_capture.capture.cache_clear()
                        biome_capture.atlas.cache_clear(); biome_capture.source_sprite.cache_clear()
                    if not args.secondary_viewport:
                        record_action(row, "load_application_cold", load, cold_setup, confirm_load)
                        cold_cache.cleanup(); cold_cache = None
                        b.DERIVED_WORLD_CACHE_DIR = str(cache_root / "warm" / scene)
                        record_action(row, "load_warm", load, teardown=confirm_load)
                    else:
                        b.DERIVED_WORLD_CACHE_DIR = str(cache_root / "warm" / scene)
                        load(); complete(); confirm_load()
                        row["load_timing"] = "Not repeated at secondary viewport"
                    row["blocks"] = len(app.world.blocks)
                    row["bounds"] = [app.world.width, app.world.depth, app.world.height, app.world.min_y]
                    select_variant("candidate"); fit_setup()
                    pygame.image.save(app.screen, str(out / (scene + "-fit.png")))
                    def pan():
                        x, y = point
                        shift = app._worldSurfaceMargin // 2 + 20
                        events([pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=2, pos=(x, y)),
                                pygame.event.Event(pygame.MOUSEMOTION, pos=(x + shift, y), rel=(shift, 0), buttons=(0, 1, 0)),
                                pygame.event.Event(pygame.MOUSEBUTTONUP, button=2, pos=(x + shift, y))])
                    record_action(row, "pan", lambda: camera_action(pan), fit_setup)
                    record_action(row, "zoom", lambda: camera_action(lambda: events([pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1)])), fit_setup)
                    record_action(row, "rotate", lambda: camera_action(lambda: key(pygame.K_e)), fit_setup)
                    def unfit():
                        fit_setup(); app.renderer.offsetX += 180; app.targetOffsetX = app.renderer.offsetX
                        app._invalidateViewCaches(); complete()
                    record_action(row, "fit", lambda: camera_action(lambda: key(pygame.K_HOME)), unfit)
                    def focused_setup():
                        fit_setup()
                        for _ in range(16):
                            if app.zoomLevel >= .3:
                                break
                            app._handleZoom(.1, width//2, height//2)
                            # Settle each real wheel step. Stacking steps without
                            # presenting scales one tiny Fit fallback into a huge
                            # temporary surface, unlike the measured gesture.
                            complete()
                        assert app.zoomLevel >= .3, "Focused zoom did not advance"
                        complete()
                        app._biomeViewSurfaces.clear()
                    if not small and not args.secondary_viewport:
                        record_action(row, "focused_pan_rebuild", lambda: camera_action(pan), focused_setup)
                        record_action(row, "focused_zoom_rebuild", lambda: camera_action(lambda: events([
                            pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1)])), focused_setup)
                        record_action(row, "focused_rotation_rebuild", lambda: camera_action(lambda: key(pygame.K_e)), focused_setup)
                    def cold_render():
                        app._invalidateViewCaches(); app._biomeViewSurfaces.clear()
                    record_action(row, "cold_rebuild", cold_render, fit_setup)
                    row["actions"]["stable_full_frame"] = {}
                    for label in variants:
                        select_variant(label); fit_setup()
                        stable = []
                        for _ in range(93):
                            started = time.perf_counter(); app._render()
                            stable.append((time.perf_counter() - started) * 1000)
                        row["actions"]["stable_full_frame"][label] = distribution(stable[3:])
                    # Real pointer hit test, edit, invalidation and final presentation.
                    # Find a valid pixel before timing; timed motion repeats the hit test.
                    for operation, button in (("placement", 1), ("removal", 3)):
                        before = dict(app.world.blocks)
                        def edit_setup():
                            fit_setup()
                            app.selectedBlock = b.BlockType.DIAMOND_BLOCK
                            for y in range(height // 3, 2 * height // 3, 12):
                                for x in range(width // 3, 2 * width // 3, 12):
                                    app._updateHoveredCell(x, y)
                                    cell = app.hoveredCell if button == 1 else app.hoveredSourceBlock
                                    if cell and app.world.isInBounds(*cell) and (
                                            button == 3 or app.world.getBlock(*cell) != b.BlockType.DIAMOND_BLOCK):
                                        point[:] = [x, y]
                                        return
                            raise AssertionError(f"No editable visible pixel in {scene}")
                        def edit():
                            pos = tuple(point)
                            events([pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)),
                                    pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=pos),
                                    pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=pos)])
                        def confirm_edit():
                            assert app.world.blocks != before, "Pointer gesture did not change the world"
                        def undo():
                            started = time.perf_counter()
                            events([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z, mod=pygame.KMOD_CTRL)], pygame.KMOD_CTRL)
                            complete()
                            elapsed = (time.perf_counter() - started) * 1000
                            assert app.world.blocks == before, "Undo did not restore exact blocks"
                            return elapsed
                        record_action(row, operation, edit, edit_setup, undo, confirm_edit)
                    point[:] = [width // 2, height // 2]
                    row["actions"]["undo"] = {label: distribution(values) for label, values in row.pop("undo_samples").items()}
                    select_variant("candidate")
                    fit_setup(); cold_render()
                    if not args.secondary_viewport:
                        profile = cProfile.Profile(); profile.enable(); complete(); profile.disable()
                        with (out / (scene + "-profile.txt")).open("w") as handle:
                            pstats.Stats(profile, stream=handle).strip_dirs().sort_stats("cumulative").print_stats(40)
                    else:
                        complete()
                    assert app._worldSurfaceCache is not None
                    row["world_surface_opaque_pixels"] = pygame.mask.from_surface(app._worldSurfaceCache, 0).count()
                    assert row["world_surface_opaque_pixels"] > 0, "Blank world is not an equivalence result"
                    row["world_surface_rgba_sha256"] = hashlib.sha256(pygame.image.tobytes(app._worldSurfaceCache, "RGBA")).hexdigest()
                    row["resources_after"] = resources()
                    row["coordinate_cache_bytes"] = app._worldViewGeometry.retained_bytes
                    save_report(); print(scene, row["blocks"], "complete", flush=True)
        finally:
            try:
                if pygame.get_init():
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
                    app._shutdown()
            finally:
                app.worldLoadExecutor.shutdown(wait=True, cancel_futures=True)
                if hasattr(app, "_saveExecutor"):
                    app._saveExecutor.shutdown(wait=True)
                pygame.quit()
                if cold_cache is not None:
                    cold_cache.cleanup()
                temporary.cleanup()
                report["shutdown"] = dict(sdl_closed=not pygame.get_init(), resources=resources())
                report["storage_after"] = budget.require_budget(args.storage_receipt, 0)
                save_report()
    report["complete"] = True
    save_report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
