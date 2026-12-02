
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.database.models import Incident


class IncidentRepository:

    def __init__(self, db: Session):
        self.db = db

    def create_incident(
        self,
        router_name: str,
        router_ip: str,
        outage_start: datetime,
        detection_time: datetime,
    ) -> Incident:

        incident = Incident(
            router_name=router_name,
            router_ip=router_ip,
            outage_start=outage_start,
            detection_time=detection_time,
            status="ONGOING",
            description="Network connectivity lost.",
        )

        self.db.add(incident)
        self.db.commit()
        self.db.refresh(incident)

        return incident

    def resolve_incident(
        self,
        incident_id: int,
        recovery_time: datetime,
        downtime_seconds: int,
    ) -> Incident | None:

        incident = self.db.get(Incident, incident_id)

        if incident is None:
            return None

        incident.recovery_time = recovery_time
        incident.downtime_seconds = downtime_seconds
        incident.status = "RESOLVED"
        incident.description = "Network connectivity recovered."

        self.db.commit()
        self.db.refresh(incident)

        return incident
