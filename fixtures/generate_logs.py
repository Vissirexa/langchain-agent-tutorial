"""Synthetic log corpus for the incident-triage agent.

Fixture code — not part of the agent. Regenerate with:  python generate_logs.py

The planted causal chain:
    payment-service scaled 6 -> 2 instances. The survivors saturate, authorize
    latency climbs past checkout's 3000ms timeout, checkout starts returning 504s.

    - checkout-service logs name payment-service as the thing timing out  (the symptom)
    - payment-service logs show slow/failed authorizes with NO cause       (a dead end)
    - the instance drop is visible only via get_service_health()           (the cause)

So the answer requires search_logs -> get_service_health, in that order.
Deliberate noise: inventory-service cache warnings and an auth-service batch
failure, both unrelated, both plausible enough to chase.
"""

import random
from datetime import datetime, timedelta, timezone

SEED = 20260801
TOTAL_MINUTES = 60          # corpus spans the last hour
INCIDENT_MINUTES = 18       # incident occupies the final stretch
NORMAL_LINES = 150
OUTFILE = "logs.txt"

random.seed(SEED)


def new_trace() -> str:
    return f"{random.getrandbits(32):08x}"


def fmt(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- normal traffic

NORMAL = {
    "checkout-service": [
        ("INFO", "GET /api/v1/checkout/cart/{cart} 200 in {ms}ms"),
        ("INFO", "POST /api/v1/checkout/submit 200 in {ms}ms"),
        ("INFO", "checkout session opened for cart={cart}"),
        ("INFO", "applied promotion code=SAVE10 cart={cart}"),
    ],
    "payment-service": [
        ("INFO", "POST /api/v1/payments/authorize 200 in {ms}ms"),
        ("INFO", "payment captured amount={amt} currency=USD"),
        ("INFO", "tokenized instrument for principal={principal}"),
    ],
    "inventory-service": [
        ("INFO", "GET /api/v1/inventory/sku/{sku} 200 in {ms}ms"),
        ("INFO", "reserved {n} units sku={sku}"),
        ("INFO", "released expired reservation sku={sku}"),
    ],
    "auth-service": [
        ("INFO", "POST /api/v1/auth/token 200 in {ms}ms"),
        ("INFO", "token validated for principal={principal}"),
        ("INFO", "refreshed session for principal={principal}"),
    ],
}


def fill(template: str) -> str:
    return template.format(
        ms=random.randint(8, 260),
        cart=f"c-{random.getrandbits(24):06x}",
        sku=f"SKU-{random.randint(10000, 99999)}",
        amt=f"{random.uniform(12, 480):.2f}",
        principal=f"u-{random.randint(100000, 999999)}",
        n=random.randint(1, 4),
    )


def build() -> list[tuple[datetime, str]]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now - timedelta(minutes=TOTAL_MINUTES)
    incident_start = now - timedelta(minutes=INCIDENT_MINUTES)
    rows: list[tuple[datetime, str]] = []

    def emit(dt, level, service, msg, trace=None):
        trace = trace or new_trace()
        rows.append((dt, f"{fmt(dt)}  {level:<5}  {service:<18}  [trace={trace}]  {msg}"))

    def rand_time(lo: datetime, hi: datetime) -> datetime:
        span = (hi - lo).total_seconds()
        return lo + timedelta(seconds=random.uniform(0, span))

    # Background traffic across the whole window, INFO-heavy.
    for _ in range(NORMAL_LINES):
        service = random.choice(list(NORMAL))
        level, template = random.choice(NORMAL[service])
        emit(rand_time(start, now), level, service, fill(template))

    # --- the incident -------------------------------------------------------
    # payment-service degrades first; checkout notices ~90s later.
    for _ in range(14):
        dt = rand_time(incident_start, now)
        emit(dt, "WARN", "payment-service",
             f"authorize exceeded latency target: {random.randint(1800, 4600)}ms")

    for _ in range(6):
        dt = rand_time(incident_start + timedelta(minutes=4), now)
        emit(dt, "ERROR", "payment-service",
             "authorize failed: deadline exceeded after 5000ms")

    # checkout's view: it names payment-service, but never explains why.
    for _ in range(16):
        dt = rand_time(incident_start + timedelta(minutes=1, seconds=30), now)
        trace = new_trace()
        emit(dt, "ERROR", "checkout-service",
             "POST /api/v1/checkout/submit failed: upstream timeout calling "
             "payment-service after 3000ms", trace)
        # same trace id surfaces on the payment side — a free correlation path
        emit(dt - timedelta(milliseconds=random.randint(2600, 2980)),
             "WARN", "payment-service",
             f"authorize request queued, awaiting worker: {random.randint(900, 2400)}ms",
             trace)

    for _ in range(5):
        dt = rand_time(incident_start + timedelta(minutes=3), now)
        emit(dt, "WARN", "checkout-service",
             f"retrying payment authorization attempt={random.randint(2, 3)}/3")

    for _ in range(7):
        dt = rand_time(incident_start + timedelta(minutes=5), now)
        emit(dt, "ERROR", "checkout-service",
             "504 returned to client: payment-service unresponsive")

    # --- noise that looks relevant and is not -------------------------------
    for _ in range(5):
        emit(rand_time(start, now), "WARN", "inventory-service",
             f"sku cache miss rate elevated: {random.randint(18, 34)}%")

    for _ in range(2):
        emit(rand_time(start, now), "ERROR", "auth-service",
             "token refresh failed for principal=svc-batch-loader: expired credential")

    rows.sort(key=lambda r: r[0])
    return rows


if __name__ == "__main__":
    rows = build()
    with open(OUTFILE, "w") as fh:
        fh.write("\n".join(line for _, line in rows) + "\n")
    print(f"wrote {len(rows)} lines to {OUTFILE}")
