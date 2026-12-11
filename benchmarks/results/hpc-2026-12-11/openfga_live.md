# OpenFGA live-server equivalence

Server: `http://127.0.0.1:18080` (in-memory datastore). Each request sent to `POST /stores/{id}/check`.
Latency is the HTTP round trip on loopback, not an in-process engine number.

| Size | Tuples | Checked | Mismatches vs YOG | Mismatches vs local evaluator | HTTP p50 µs | HTTP p95 µs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| small | 87 | 300 | 2 | 2 | 1885.0 | 2198.6 |
| medium | 683 | 300 | 0 | 0 | 1905.7 | 2158.6 |
| large | 4606 | 300 | 0 | 0 | 2157.4 | 2590.4 |

Total checked: **900**, mismatches vs YOG: **2**.
