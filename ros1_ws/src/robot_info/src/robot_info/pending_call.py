"""Hand a ROS service request from a callback thread to the main (pygame) thread and wait for its answer.

rospy runs every service callback in its own thread, but the game state belongs to the main loop. The
callback creates a PendingCall, puts it in a queue.Queue and waits; the main loop takes it, computes the
answer with the game state and calls answer(). No game data is touched outside the main thread.
"""

import threading


class PendingCall:
    """One service request waiting for the main loop to answer it."""

    def __init__(self, service_name, request):
        self.service_name = service_name  # which service the request belongs to
        self.request = request
        self.response = None
        self.answered = threading.Event()

    def answer(self, response):
        """Called by the main loop: store the response and wake up the waiting callback."""
        self.response = response
        self.answered.set()

    def wait(self, timeout):
        """Called by the service callback: the response, or None if the main loop did not answer in time."""
        if self.answered.wait(timeout):
            return self.response
        return None
