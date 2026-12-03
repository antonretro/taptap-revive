"""Virtual box: nothing is sent anywhere. Lets you build and preview shows
without hardware. The editor's on-screen preview always works anyway."""
from .base import Driver


class SimDriver(Driver):
    kind = "sim"

    async def send_changes(self, changes):
        pass
