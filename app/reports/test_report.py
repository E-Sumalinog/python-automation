
from app.database.connection import SessionLocal
from app.database.models import Incident
from app.reports.incident_report import IncidentReportGenerator


def main():

    db = SessionLocal()

    try:
        incident = (
            db.query(Incident)
            .filter(Incident.status == "RESOLVED")
            .order_by(Incident.id.desc())
            .first()
        )

        if incident is None:
            print("No resolved incidents found in database.")
            return

        print("Testing incident report generation...")
        print(f"Incident ID: {incident.id}")
        print(f"Router: {incident.router_name}")

        generator = IncidentReportGenerator()

        files = generator.generate(incident)

        print("\nREPORTS GENERATED SUCCESSFULLY!")
        print(f"PNG: {files['png']}")
        print(f"PDF: {files['pdf']}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
