# 0004. Application sources in a Docker volume, not a bind mount

**Context.** The projects before this one mount the PHP sources from the Windows disk. Measured A,
B, A with the same requests and limits: a bind mount gave a median of 107 ms and 50 requests per
second; a Docker volume gave 8 ms and 408 requests per second.

**Decision.** The pinned sources are copied into a Docker volume by the setup step. Nothing under
the upstream sources is edited.

**Consequences.** Every number describes the application, not Windows file sharing. The effect was
measured on Windows only, so on Linux the difference may be small, and the volume costs a copy
at start. The environment-specific trap is written in [stage 1](../stage-1-spikes.md).
