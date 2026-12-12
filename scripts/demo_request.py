import json
import urllib.request


def main() -> None:
    payload = {
        "work_order_id": "WO-1842",
        "site_label": "North Clinic AHU-2",
        "dispatch_status": "completed",
        "photo_observations": ["Condensate line is clear", "Panel is secured"],
        "technician_follow_up": "Confirm room pressure reading after 24 hours",
    }
    request = urllib.request.Request(
        "http://127.0.0.1:8000/work-orders",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request) as response:
        print(response.read().decode("utf-8"))


if __name__ == "__main__":
    main()
