"""Regenerate the two synthetic demo PDFs (needs reportlab; not a runtime dependency)."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

HERE = Path(__file__).parent
S = getSampleStyleSheet()

BENEFITS = ("BLUEFIN ANALYTICS PVT. LTD. - EMPLOYEE BENEFITS GUIDE 2026", [
    "SYNTHETIC DOCUMENT created for the ForgeAI demo. Bluefin Analytics is a fictional company. Policy owner: Total Rewards team.",
    ("GROUP MEDICAL INSURANCE", "All full-time employees are covered from their date of joining. The sum insured is INR 500,000 per family per policy year, covering the employee, spouse and up to 2 children. Employees may add dependent parents for an annual premium of INR 9,000 per parent, deducted from salary. Cashless treatment is available at network hospitals; other claims must be submitted within 30 days of discharge."),
    ("LIFE AND ACCIDENT COVER", "Term life insurance is provided at 3 times annual cost-to-company (CTC). Personal accident cover is INR 2,000,000 per employee."),
    ("RETIREMENT BENEFITS", "The company contributes 12% of basic salary to the Provident Fund. Gratuity is payable after 5 years of continuous service."),
    ("MEAL AND INTERNET ALLOWANCES", "Every employee receives a meal card loaded with INR 2,200 per month. Employees approved for remote work receive internet reimbursement of up to INR 1,000 per month against a bill."),
    ("LEARNING ALLOWANCE", "Employees may claim up to INR 25,000 per financial year for job-related courses approved in advance by their manager. Claims must be submitted within 30 days of completing the course."),
    ("WELLNESS", "Employees aged 30 and above receive a free annual health check-up. The Employee Assistance Programme provides free, confidential counselling 24 hours a day, 7 days a week."),
])

SUPPLIERS = ("MERIDIAN SHIP MANAGEMENT - APPROVED SUPPLIER DIRECTORY", [
    "SYNTHETIC DOCUMENT created for the ForgeAI demo. All supplier names are fictional. Directory revision 2026-09.",
    ("SUP-01 ORION MARINE ENGINE PARTS", "Location: Singapore. Categories: main engine spares (MAN B&W). Status: Approved. OEM-authorised distributor. Payment terms: 60 days. Quality rating: 4.6 out of 5. Certifications: ISO 9001."),
    ("SUP-02 NORDKAPP TURBO AND HYDRAULICS", "Location: Rotterdam, Netherlands. Categories: turbochargers, steering gear hydraulics. Status: Approved. Payment terms: 45 days. Quality rating: 4.4 out of 5. Certifications: ISO 9001, ISO 14001."),
    ("SUP-03 PACIFIC GENSET SUPPLY", "Location: Busan, South Korea. Categories: generator engine spares (Yanmar). Status: Approved. Payment terms: 60 days. Quality rating: 4.1 out of 5."),
    ("SUP-04 SEPARATOR SERVICES ASIA", "Location: Mumbai, India. Categories: purifiers, boiler burner parts. Status: Probation since August 2026 after two late deliveries. Payment terms: 30 days. Quality rating: 3.2 out of 5."),
    ("SUP-05 HARBOUR PUMP AND SEAL CO.", "Location: Shanghai, China. Categories: pumps and mechanical seals. Status: Approved. Payment terms: 60 days. Quality rating: 4.3 out of 5."),
    ("SUP-06 BALTIC COMPRESSOR PARTS", "Location: Gdansk, Poland. Categories: air compressor spares. Status: Approved. Payment terms: 60 days. Quality rating: 4.0 out of 5."),
    ("SUP-07 SAFESEA SYSTEMS", "Location: Hamburg, Germany. Categories: pollution-prevention sensors, fire detection. Status: Approved. Payment terms: 30 days. Quality rating: 4.7 out of 5. Certifications: ISO 9001, MED approved."),
    ("SUP-08 DECKLINE EQUIPMENT", "Location: Piraeus, Greece. Categories: deck machinery, lifesaving appliances. Status: Suspended pending audit of lifeboat hook certification. Payment terms: 60 days. Quality rating: 2.8 out of 5."),
    ("ORDERING NOTES", "Orders above USD 5,000 require three quotations. Send all requests for quotation through the procurement system; do not contact suppliers by personal email."),
])


def build(path: Path, title: str, sections: list) -> None:
    P = lambda text, style: Paragraph(text.replace("&", "&amp;"), S[style])  # noqa: E731
    story = [P(title, "Title")]
    for s in sections:
        if isinstance(s, str):
            story += [P(s, "Italic"), Spacer(1, 8)]
        else:
            story += [P(s[0], "Heading2"), P(s[1], "BodyText"), Spacer(1, 6)]
    SimpleDocTemplate(str(path), pagesize=A4).build(story)


build(HERE / "hr_policy/docs/employee_benefits.pdf", *BENEFITS)
build(HERE / "procurement/docs/supplier_directory.pdf", *SUPPLIERS)
