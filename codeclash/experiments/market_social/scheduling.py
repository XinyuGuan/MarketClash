"""Bounded scheduling of independent runs; result order never depends on timing."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait


def ordered_map(function, items, workers):
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    items = list(items)
    if workers == 1 or len(items) <= 1:
        return [function(item) for item in items]
    results = [None] * len(items)
    remaining = iter(enumerate(items))
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        pending = {
            pool.submit(function, item): index
            for index, item in [next(remaining) for _ in range(min(workers, len(items)))]
        }
        try:
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                # Observe every completed error before launching another job.
                for future in done:
                    results[pending.pop(future)] = future.result()
                for _ in done:
                    entry = next(remaining, None)
                    if entry is not None:
                        index, item = entry
                        pending[pool.submit(function, item)] = index
        except BaseException:
            for future in pending:
                future.cancel()
            raise
    return results
