
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.database.models import Incident


def view_incidents():

    db = SessionLocal()

    try:
        statement = select(Incident).order_by(Incident.id)

        incidents = db.scalars(statement).all()

        print("\n" + "=" * 60)
        print("MIKROTIK INCIDENT HISTORY")
        print("=" * 60)

        if not incidents:
            print("No incidents found.")
            return

        for incident in incidents:

            print(f"\nIncident ID: {incident.id}")
            print(f"Router: {incident.router_name}")
            print(f"Router IP: {incident.router_ip}")
            print(f"Outage Started: {incident.outage_start}")
            print(f"Detected At: {incident.detection_time}")
            print(f"Recovered At: {incident.recovery_time}")
            print(f"Downtime: {incident.downtime_seconds} seconds")
            print(f"Status: {incident.status}")
            print(f"Description: {incident.description}")

            print("-" * 60)

        print(f"\nTotal incidents: {len(incidents)}")

    finally:
        db.close()


if __name__ == "__main__":
    view_incidents()
