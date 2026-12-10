import threading, queue, time

box = queue.Queue()

def slow_walker(seconds):
    time.sleep(seconds)
    box.put(f"done after {seconds}s")

for seconds in [1,5]:
    threading.Thread(target=slow_walker, args=(seconds,), daemon=True).start()
    try:
        print(box.get(timeout=3))
    except queue.Empty:
        print(f"gave up waiting after 3s (worker needed {seconds}s)")