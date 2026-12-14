# Feature status — v1.1.0 frozen candidate

| Feature | Evidence and scope |
|---|---|
| PDP/PEP, AuditEvent, Provenance | Implemented and synthetic regression-tested; emitted resources official validator checked; HAPI persistence and reference retrieval tested, not HAPI policy enforcement. |
| Broker HMAC linkage, deduplication, single-release small-cell suppression | Implemented and synthetic tested; broker Parameters validator checked; not proof of cryptographic/privacy security. |
| Token-list and HIE consent-state checks | Implemented and synthetic tested; both clean and stale-key scenario recalculated from HAPI-retrieved inputs. Version identity only, not policy correctness; retrospective detection not prevention. |
| Integrity-aware MeasureReport | Three extensions, local CodeSystems and two draft Measure definitions validator checked in synthetic mode; seven reports persisted and checked on HAPI. Python criteria not validated/executed by generic Measure engine. |
| Misclassification, identity mismatch, varying technical gaps, outcome-dependent opt-out | Episode-level simulation; not externally validated real-world failure rates. One non-connected practice implemented in reference pipeline. |
| Production interoperability, real-world clinical validity, lawful disclosure, durable storage, comprehensive privacy | Not established. |

See VERIFICATION.md for the residual warning register. Unknown-token widening allowances are not stratum counts; exact counts are disjoint or omitted. Small-cell protection is single-release only. Historical feature status preserved in history/pre-freeze/FEATURE_STATUS.md.
