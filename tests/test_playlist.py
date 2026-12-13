import asyncio

from leddmx.playlist import PlaylistRunner, Step, build_steps


def test_build_steps():
    steps = build_steps(["e001", {"effect": "e002", "seconds": 30}, "", {"key": "auto"}], 60)
    assert steps == [Step("e001", 60), Step("e002", 30), Step("auto", 60)]
    assert build_steps(["e001"], 1) == [Step("e001", 5)]  # minimum


def run(coro):
    return asyncio.run(coro)


def test_runner_loops_and_stops():
    applied = []

    async def main():
        async def apply(key):
            applied.append(key)

        async def fast_sleep(_s):
            await asyncio.sleep(0)

        r = PlaylistRunner(apply, lambda: None, sleep=fast_sleep)
        r.start("x", [Step("a", 5), Step("b", 5)])
        assert r.running and r.name == "x"
        for _ in range(20):
            await asyncio.sleep(0)
        r.stop()
        await asyncio.sleep(0)
        assert not r.running and r.name is None

    run(main())
    assert applied[:4] == ["a", "b", "a", "b"]


def test_runner_next_skips_wait():
    applied = []

    async def main():
        async def apply(key):
            applied.append(key)

        r = PlaylistRunner(apply, lambda: None)  # real sleep: 5 s per step
        r.start("x", [Step("a", 5), Step("b", 5)])
        await asyncio.sleep(0.01)
        r.next()
        await asyncio.sleep(0.01)
        r.stop()

    run(main())
    assert applied == ["a", "b"]


def test_runner_survives_errors_then_gives_up():
    calls = []
    changes = []

    async def main():
        async def apply(key):
            calls.append(key)
            raise RuntimeError("offline")

        async def fast_sleep(_s):
            await asyncio.sleep(0)

        r = PlaylistRunner(apply, lambda: changes.append(1), sleep=fast_sleep)
        r.start("x", [Step("a", 5)])
        for _ in range(50):
            await asyncio.sleep(0)
        assert not r.running and r.name is None

    run(main())
    assert len(calls) == 3
