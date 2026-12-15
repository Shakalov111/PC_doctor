from __future__ import annotations

import psutil

from .base import Collector


class NetworkCollector(Collector):
    name = "network"

    def collect(self) -> dict:
        counters = psutil.net_io_counters()
        if counters is None:
            return {"available": False}
        return {
            "available": True,
            "bytes_sent_mb": round(counters.bytes_sent / (1024 ** 2), 1),
            "bytes_received_mb": round(counters.bytes_recv / (1024 ** 2), 1),
            "packets_sent": counters.packets_sent,
            "packets_received": counters.packets_recv,
            "errors_in": counters.errin,
            "errors_out": counters.errout,
            "drops_in": counters.dropin,
            "drops_out": counters.dropout,
        }
