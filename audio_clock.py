"""Smooth a coarse device clock without waiting for its first whole second."""
class AudioClock:
    def __init__(self):
        self.position = None
        self.stamp = None
        self.reported = None
        self.advanced_at = None

    def observe(self, seconds, now):
        seconds = float(seconds)
        if self.position is None or seconds < self.reported:
            estimate = seconds
            self.advanced_at = now
        else:
            estimate = self.position + max(0, now-self.stamp)
            # A whole-second report is an interval, not an exact timestamp.
            # Keep the local clock smooth while it lies in that interval.
            estimate = max(seconds, min(estimate, seconds+1.0))
            if seconds != self.reported:
                self.advanced_at = now
        self.position, self.stamp, self.reported = estimate, now, seconds
        return estimate

    def stalled(self, now, timeout=2.5):
        return self.advanced_at is not None and now-self.advanced_at > timeout
