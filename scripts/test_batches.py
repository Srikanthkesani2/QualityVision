
import json
import os

from datetime import date
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = os.environ.get("QV_BATCH_TEST_API", "http://127.0.0.1:5000/api").rstrip("/")


def api(method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None

    req = Request(
        BASE + path,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urlopen(req, timeout=30) as response:
            return response.status, json.loads(response.read())

    except HTTPError as error:
        return error.code, json.loads(error.read())


def check(condition, message):
    if not condition:
        raise AssertionError(message)

    print("PASS:", message)


status, suppliers = api("GET", "/suppliers")
check(status == 200, "Supplier API working")

active = [s for s in suppliers if s["status"] == "Active"]

if active:
    supplier = active[0]
else:
    status, supplier = api(
        "POST",
        "/suppliers",
        {"name": "Demo Bottle Supplier"},
    )
    check(status == 201, "Supplier created")

status, batch = api(
    "POST",
    "/batches",
    {
        "supplier_id": supplier["id"],
        "product_name": "Water Bottle 500ml",
        "quantity": 1000,
        "manufacture_date": date.today().isoformat(),
    },
)

check(status == 201, "Batch registered")
check(batch["delivery_status"] == "Dispatched", "Initial status correct")
check(batch["can_inspect"] is False, "Inspection blocked before receipt")

batch_id = batch["id"]
path = f"/batches/{batch_id}/status"

status, result = api(
    "PATCH", path, {"delivery_status": "Received", "actual_quantity": 1000}
)
check(status == 409, "Invalid transition blocked")

status, result = api(
    "PATCH", path, {"delivery_status": "In transit"}
)
check(
    status == 200 and result["delivery_status"] == "In transit",
    "In transit status working",
)

status, result = api(
    "PATCH", path, {"delivery_status": "Received", "actual_quantity": 1000}
)
check(
    status == 200 and result["delivery_status"] == "Received",
    "Received status working",
)

check(result["can_inspect"] == result["model_ready"], "Inspection eligibility reflects model availability")
check(result["received_at"] is not None, "Receipt timestamp recorded")

status, result = api(
    "PATCH", path, {"delivery_status": "Dispatched"}
)
check(status == 409, "Backward transition blocked")

status, result = api("GET", f"/batches/{batch_id}")
check(status == 200, "Batch details working")

status, results = api("GET", "/batches?status=Received")
check(
    status == 200 and any(b["id"] == batch_id for b in results),
    "Batch filtering working",
)

print("\nBatch ID:", batch_id)
print("Batch code:", batch["batch_code"])
print("\nALL BATCH TESTS PASSED")
