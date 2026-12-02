
from app.telegram.notifier import TelegramNotifier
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
            print("No resolved incident found.")
            return

        notifier = TelegramNotifier()
        generator = IncidentReportGenerator()

        files = generator.generate(incident)

        notifier.send_message_sync(
            f"MIKROTIK INCIDENT REPORT\n\n"
            f"Incident ID: {incident.id}\n"
            f"Router: {incident.router_name}\n"
            f"Status: {incident.status}\n"
            f"Downtime: {incident.downtime_seconds} seconds\n\n"
            f"Sending PNG evidence and PDF report..."
        )

        notifier.send_photo_sync(
            files["png"],
            caption=f"Incident #{incident.id} - PNG Evidence",
        )

        notifier.send_document_sync(
            files["pdf"],
            caption=f"Incident #{incident.id} - PDF Report",
        )

        print("PNG and PDF successfully sent to Telegram.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
