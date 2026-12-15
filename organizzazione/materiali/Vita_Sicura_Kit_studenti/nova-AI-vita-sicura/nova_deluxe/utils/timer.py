import time

class Timer:

    def __init__(self):
        self.start_time = time.time()

    def elapsed_time(self):
        return time.time() - self.start_time

    def reset(self):
        self.start_time = time.time()

    def elapsed_time_formatted(self):
        elapsed = self.elapsed_time()
        return f"{elapsed:.3f} seconds"

