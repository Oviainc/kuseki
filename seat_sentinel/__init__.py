"""Seat Sentinel — SaaS seat-waste sentinel (Sièges Dormants, IDEA #31).

Reads a CSV of software seats, flags the waste a firm is already
paying for — idle seats, wrong-tier seats, leaver seats, duplicate
tools — and produces a dated savings register plus a reclaim pack
draft per firm. Local only: CSV in, files out, nothing is sent
anywhere and no vendor API is called.
"""

__version__ = "0.1.0"
