# Production container footprint

Image `groundcheck-api:m9` (sha256:d88169895c50), commit `6f40fc8`, dirty False. 2026-12-19T21:29:53Z.
Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs.
Real Postgres 16 and Redis 7 containers; models baked into the image.

| Measure | Value |
|---|---|
| Image size (uncompressed) | 910.2 MB |
| `docker images` size | 910MB |
| Start to /health | 1.11 s |
| Start to /ready (verifier loaded) | 2.22 s |
| Memory after /ready | 665.4 MiB |
| Peak memory during 30 checks | 679.0 MiB |
| Memory after the checks | 679.0 MiB |
| Checks: claims checked | 153 |
| Check latency mean / p50 / max | 0.863 / 0.725 / 2.735 s |

Memory is `docker stats` (cgroup usage, includes page cache of the model files), sampled every 0.2 s, so short spikes between samples can be missed.
