
from pathlib import Path
from datetime import datetime

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


BASE_DIR = Path(__file__).resolve().parents[2]
REPORTS_DIR = BASE_DIR / "reports"

REPORTS_DIR.mkdir(parents=True, exist_ok=True)


class IncidentReportGenerator:

    def generate(self, incident):

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"incident_{incident.id}_{timestamp}"

        png_path = REPORTS_DIR / f"{filename}.png"
        pdf_path = REPORTS_DIR / f"{filename}.pdf"

        self.generate_png(incident, png_path)
        self.generate_pdf(incident, pdf_path)

        return {
            "png": png_path,
            "pdf": pdf_path,
        }

    def generate_png(self, incident, output_path):

        fig, ax = plt.subplots(figsize=(11, 6))

        fig.patch.set_facecolor("#101827")
        ax.set_facecolor("#101827")
        ax.axis("off")

        details = [
            ("INCIDENT ID", str(incident.id)),
            ("ROUTER", incident.router_name),
            ("ROUTER IP", incident.router_ip),
            ("STATUS", incident.status),
            ("OUTAGE START", str(incident.outage_start)),
            ("DETECTED AT", str(incident.detection_time)),
            ("RECOVERED AT", str(incident.recovery_time)),
            (
                "DOWNTIME",
                f"{incident.downtime_seconds or 0} seconds",
            ),
        ]

        fig.text(
            0.08, 0.88,
            "MIKROTIK NETWORK MONITOR",
            fontsize=21,
            color="white",
            weight="bold",
        )

        fig.text(
            0.08, 0.79,
            "NETWORK INCIDENT EVIDENCE REPORT",
            fontsize=13,
            color="#60a5fa",
        )

        y_position = 0.65

        for label, value in details:

            fig.text(
                0.10, y_position,
                label,
                fontsize=10,
                color="#93a4b8",
            )

            fig.text(
                0.42, y_position,
                value,
                fontsize=11,
                color="white",
            )

            y_position -= 0.075

        fig.text(
            0.08, 0.06,
            f"Generated: {datetime.now():%Y-%m-%d %H:%M:%S}",
            fontsize=9,
            color="#93a4b8",
        )

        plt.savefig(
            output_path,
            dpi=180,
            bbox_inches="tight",
            facecolor=fig.get_facecolor(),
        )

        plt.close(fig)

    def generate_pdf(self, incident, output_path):

        document = SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )

        styles = getSampleStyleSheet()

        story = []

        story.append(
            Paragraph(
                "MikroTik Network Incident Report",
                styles["Title"],
            )
        )

        story.append(Spacer(1, 10 * mm))

        data = [
            ["Field", "Incident Details"],
            ["Incident ID", str(incident.id)],
            ["Router", incident.router_name],
            ["Router IP", incident.router_ip],
            ["Status", incident.status],
            ["Outage Start", str(incident.outage_start)],
            ["Detection Time", str(incident.detection_time)],
            ["Recovery Time", str(incident.recovery_time)],
            [
                "Downtime",
                f"{incident.downtime_seconds or 0} seconds",
            ],
            ["Description", incident.description or "N/A"],
        ]

        table = Table(data, colWidths=[45 * mm, 115 * mm])

        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 8),
            ])
        )

        story.append(table)
        story.append(Spacer(1, 15 * mm))

        story.append(
            Paragraph(
                f"Report generated on "
                f"{datetime.now():%Y-%m-%d %H:%M:%S}",
                styles["Normal"],
            )
        )

        document.build(story)
